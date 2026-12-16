from decimal import Decimal
from django.db import transaction
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework import status

from cart.models import Cart,CartItem
from accounts.models import Address
from catalog.models import ProductVariant

from .models import Order, OrderItem
from .serializers import CheckoutSerializer, OrderSerializer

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
            tax = Decimal("0.00")
            shipping = Decimal("0.00")

            total = subtotal - discount + tax + shipping

            # 7. Create order
            order= Order.objects.create(
                user=request.user,
                status = "PENDING",
                payment_status = "PENDING",
                subtotal=subtotal,
                discount_amount=discount,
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
            