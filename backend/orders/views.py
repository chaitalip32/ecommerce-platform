from decimal import Decimal
from django.db import transaction
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated, IsAdminUser
from rest_framework import status

from cart.models import Cart,CartItem
from accounts.models import Address
from catalog.models import ProductVariant

from .models import Order, OrderItem
from .serializers import CheckoutSerializer, OrderSerializer

from rest_framework.generics import ListAPIView, RetrieveAPIView
from django.utils import timezone
from promotions.models import Coupon, CouponUsage

class CheckoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = CheckoutSerializer(
            data=request.data,
            context={"request":request}
        )

        serializer.is_valid(raise_exception=True)

        shipping_id = serializer.validated_data["shipping_address_id"]
        billing_id = serializer.validated_data.get("billing_address_id")
        customer_note = serializer.validated_data.get("customer_note", "")
        coupon_code = serializer.validated_data.get("coupon_code", "")
        with transaction.atomic():

            # 1.Get customers active cart and lock it
            cart = Cart.objects.select_for_update().filter(
                user=request.user,
                status="ACTIVE"
            ).first()

            if not cart:
                return Response(
                    {"error":"Your cart is empty."},
                    status=status.HTTP_400_BAD_REQUEST
                )

            # 2. Get cart items
            cart_items = list(
                CartItem.objects.filter(cart=cart).order_by("id")
            )

            if not cart_items:
                return Response(
                    {"error": "Your cart is empty."},
                    status=status.HTTP_400_BAD_REQUEST
                )

            # 3. Lock and validate product variants
            order_item_data=[]
            subtotal = Decimal("0.00")

            for item in cart_items:

                variant = ProductVariant.objects.select_for_update().select_related(
                    "product"
                ).get(id=item.variant_id)

                if not variant.is_active or not variant.product.is_active:
                    return Response(
                        {"error":f"{variant.sku} is inactive."},
                        status=status.HTTP_400_BAD_REQUEST
                    )

                if item.quantity > variant.stock_quantity:
                    return Response(
                        {
                            "error":"Insufficient stock for {variant.sku}.",
                            "required_quantity": item.quantity,
                            "available_quantity": variant.stock_quantity
                        },
                        status=status.HTTP_400_BAD_REQUEST
                    )

                line_total = variant.price * item.quantity
                subtotal += line_total

                order_item_data.append({
                    "variant": variant,
                    "product_name": variant.product.name,
                    "sku": variant.sku,
                    "variant_name": variant.variant_name,
                    "unit_price": variant.price,
                    "quantity": item.quantity,
                    "line_total": line_total
                })

            # 4. Retrieve Adress
            shipping_address = Address.objects.get(
                id=shipping_id,
                user=request.user
            )

            billing_address = None

            if billing_id:
                billing_address = Address.objects.get(
                    id=billing_id,
                    user=request.user
                )

            # 5. Create address snapshot
            def address_snapshot(address):
                return{
                    "full_name":address.full_name,
                    "phone":address.phone,
                    "address_line_1":address.address_line_1,
                    "address_line_2":address.address_line_2,
                    "landmark":address.landmark,
                    "city":address.city,
                    "state":address.state,
                    "postal_code":address.postal_code,
                    "country":address.country,
                }

            # 6. Calculate address totals
            discount = Decimal("0.00")
            coupon = None

            tax = Decimal("0.00")
            shipping = Decimal("0.00")

            if coupon_code:

                try:
                    coupon = Coupon.objects.select_for_update().get(
                        code=coupon_code
                    )
                except Coupon.DoesNotExist:
                    return Response(
                        {"error": "Invalid coupon code."},
                        status=status.HTTP_400_BAD_REQUEST
                    )

                now = timezone.now()

                if not coupon.is_active:
                    return Response(
                        {"error": "This coupon is inactive."},
                        status=status.HTTP_400_BAD_REQUEST
                    )

                if now < coupon.starts_at:
                    return Response(
                        {"error": "This coupon is not active yet."},
                        status=status.HTTP_400_BAD_REQUEST
                    )

                if now > coupon.expires_at:
                    return Response(
                        {"error": "This coupon has expired."},
                        status=status.HTTP_400_BAD_REQUEST
                    )

                if subtotal < coupon.minimum_order_amount:
                    return Response(
                        {"error": "Minimum order amount not reached."},
                        status=status.HTTP_400_BAD_REQUEST
                    )

                # Check overall usage limit
                if (
                    coupon.usage_limit is not None
                    and coupon.usages.count() >= coupon.usage_limit
                ):
                    return Response(
                        {"error": "Coupon usage limit reached."},
                        status=status.HTTP_400_BAD_REQUEST
                    )

                # Check per-user usage limit
                user_usage_count = CouponUsage.objects.filter(
                    coupon=coupon,
                    user=request.user
                ).count()

                if user_usage_count >= coupon.per_user_limit:
                    return Response(
                        {"error": "You have already used this coupon."},
                        status=status.HTTP_400_BAD_REQUEST
                    )

                # Calculate discount
                if coupon.discount_type == "PERCENT":
                    discount = subtotal * coupon.discount_value / Decimal("100")

                    if coupon.maximum_discount is not None:
                        discount = min(discount, coupon.maximum_discount)

                else:
                    discount = coupon.discount_value

                # Discount cannot exceed subtotal
                discount = min(discount, subtotal)

                # Round to two decimal places
                discount = discount.quantize(Decimal("0.01"))

            total = subtotal - discount + tax + shipping

            # 7. Create order
            order= Order.objects.create(
                user=request.user,
                status = "PENDING",
                payment_status = "PENDING",
                subtotal=subtotal,
                discount_amount=discount,
                coupon=coupon,
                tax_amount = tax,
                shipping_amount =shipping,
                total_amount= total,
                shipping_address=address_snapshot(shipping_address),
                billing_address=(
                    address_snapshot(billing_address)
                    if billing_address else None
                ),
                customer_note=customer_note,
            )

            # Record coupon usage
            if coupon:
                CouponUsage.objects.create(
                    coupon=coupon,
                    user=request.user,
                    order=order,
                    discount_amount=discount
                )

            # 8. Create order items and reduce stock
            for item_data in order_item_data:
                OrderItem.objects.create(
                    order=order,
                    **item_data
                )

                variant = item_data["variant"]
                variant.stock_quantity -= item_data["quantity"]
                variant.save(update_fields=["stock_quantity"])

            # 9. Convert cart
            cart.status = "CONVERTED"
            cart.save(update_fields=["status","updated_at"])

        # 10. Return created order
        return Response(
            {
                "message":"Order placed successfully.",
                "order": OrderSerializer(order).data
            },
            status=status.HTTP_201_CREATED
        )

class CustomerOrderListView(ListAPIView):
    serializer_class=OrderSerializer
    permission_classes=[IsAuthenticated]

    def get_queryset(self):
        return (
            Order.objects
            .filter(user=self.request.user)
            .prefetch_related("items")
            .order_by("-placed_at")
        )

class CustomerOrderDetailView(RetrieveAPIView):
    serializer_class=OrderSerializer
    permission_classes=[IsAuthenticated]

    def get_queryset(self):
        return(
            Order.objects
            .filter(user=self.request.user)
            .prefetch_related("items")
        )

class CancelOrderView(APIView):
    permission_classes=[IsAuthenticated]

    def post(self, request, pk):
        with transaction.atomic():
            try:
                order= Order.objects.select_for_update().get(
                    id=pk,
                    user=request.user
                )
            except Order.DoesNotExist:
                return Response(
                    {"error": "Order not found."},
                    status=status.HTTP_404_NOT_FOUND
                )

            if order.status in ["SHIPPED", "DELIVERED"]:
                return Response(
                    {"error": "This order cannot be cancelled."},
                    status=status.HTTP_400_BAD_REQUEST
                )            

            if order.status in ["CANCELLED", "REFUNDED"]:
                return Response(
                    {"error": "This order is already cancelled or refunded."},
                    status=status.HTTP_400_BAD_REQUEST
                )

            order.status= "CANCELLED"
            order.save(update_fields=["status", "updated_at"])

            # Release coupon usage when order is cancelled
            if order.coupon:
                CouponUsage.objects.filter(
                    coupon = order.coupon,
                    order=order
                ).delete() 
                           
            return Response(
                {
                    "message": "Order cancelled successfully.",
                    "order_number": order.order_number,
                    "status": order.status
                },
                status=status.HTTP_200_OK
            )

class AdminUpdateOrderStatusView(APIView):
    permission_classes = [IsAdminUser]

    ALLOWED_TRANSITIONS = {
        "PENDING": ["CONFIRMED", "CANCELLED"],
        "CONFIRMED": ["PROCESSING", "CANCELLED"],
        "PROCESSING": ["SHIPPED", "CANCELLED"],
        "SHIPPED": ["DELIVERED"],
        "DELIVERED": [],
        "CANCELLED": [],
        "REFUNDED": [],
    }

    def patch(self, request, pk):
        new_status = request.data.get("status")

        if not new_status:
            return Response(
                {"error": "Status is required."},
                status=status.HTTP_400_BAD_REQUEST
            )

        new_status = str(new_status).upper()

        with transaction.atomic():
            try:
                order = Order.objects.select_for_update().get(id=pk)
            except Order.DoesNotExist:
                return Response(
                    {"error": "Order not found."},
                    status=status.HTTP_404_NOT_FOUND
                )

            allowed_statuses = self.ALLOWED_TRANSITIONS.get(order.status, [])

            if new_status not in allowed_statuses:
                return Response(
                    {
                        "error": "Invalid order status transition.",
                        "current_status": order.status,
                        "allowed_statuses": allowed_statuses
                    },
                    status=status.HTTP_400_BAD_REQUEST
                )

            previous_status = order.status

            order.status = new_status
            order.save(update_fields=["status", "updated_at"])

            return Response(
                {
                    "message": "Order status updated successfully.",
                    "order_number": order.order_number,
                    "previous_status": previous_status,
                    "status": order.status
                },
                status=status.HTTP_200_OK
            )

class OrderTrackingView(APIView):
    permission_classes = [IsAuthenticated]

    STATUS_MESSAGES = {
        "PENDING": "Your order has been placed and is awaiting confirmation.",
        "CONFIRMED": "Your order has been confirmed.",
        "PROCESSING": "Your order is being prepared.",
        "SHIPPED": "Your order has been shipped.",
        "DELIVERED": "Your order has been delivered.",
        "CANCELLED": "Your order has been cancelled.",
        "REFUNDED": "Your order has been refunded.",
    }

    def get(self, request, pk):
        try:
            order = Order.objects.get(
                id=pk,
                user=request.user
            )
        except Order.DoesNotExist:
            return Response(
                {"error": "Order not found."},
                status=status.HTTP_404_NOT_FOUND
            )

        return Response({
            "order_number": order.order_number,
            "order_status": order.status,
            "payment_status": order.payment_status,
            "tracking_message": self.STATUS_MESSAGES.get(
                order.status, "Order status unavailable."
            ),
            "placed_at": order.placed_at,
            "updated_at": order.updated_at,
        })