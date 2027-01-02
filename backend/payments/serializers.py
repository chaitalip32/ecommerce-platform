from rest_framework import serializers
from orders.models import Order
from .models import Payment


class PaymentCreateSerializer(serializers.ModelSerializer):
    order_id = serializers.IntegerField(write_only=True)

    class Meta:
        model = Payment
        fields = [
            "id",
            "order_id",
            "provider",
            "payment_method",
            "transaction_id",
            "amount",
            "currency",
            "status",
            "gateway_response",
            "paid_at",
            "created_at",
            "updated_at",
        ]

        read_only_fields = [
            "id",
            "provider",
            "transaction_id",
            "amount",
            "currency",
            "status",
            "gateway_response",
            "paid_at",
            "created_at",
            "updated_at",
        ]

    def validate_order_id(self, value):
        user = self.context["request"].user

        try:
            order = Order.objects.get(
                id=value,
                user=user
            )
        except Order.DoesNotExist:
            raise serializers.ValidationError(
                "Order does not exist or does not belong to you."
            )

        if order.status in ["CANCELLED", "REFUNDED"]:
            raise serializers.ValidationError(
                "Payment cannot be initiated for a cancelled or refunded order."
            )

        if order.payment_status == "PAID":
            raise serializers.ValidationError(
                "This order has already been paid."
            )

        if order.payments.filter(status="SUCCESS").exists():
            raise serializers.ValidationError(
                "A successful payment already exists for this order."
            )
        if order.payments.filter(
            status__in=["INITIATED", "PENDING"]
        ).exists():
            raise serializers.ValidationError(
                "A payment attempt is already in progress for this order."
            )
        
        return value

    def create(self, validated_data):
        order_id = validated_data.pop("order_id")
        order = Order.objects.get(id=order_id)

        payment_method = validated_data["payment_method"]

        payment = Payment.objects.create(
            order=order,
            provider="DUMMY",
            amount=order.total_amount,
            currency="INR",
            status="PENDING" if payment_method == "COD" else "INITIATED",
            **validated_data
        )

        return payment

class PaymentDetailSerializer(serializers.ModelSerializer):
    order_number = serializers.CharField(
        source="order.order_number",
        read_only=True
    )

    class Meta:
        model = Payment
        fields = [
            "id",
            "order",
            "order_number",
            "provider",
            "payment_method",
            "transaction_id",
            "amount",
            "currency",
            "status",
            "gateway_response",
            "paid_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields

class AdminPaymentListSerializer(serializers.ModelSerializer):
    order_number = serializers.CharField(
        source="order.order_number",
        read_only=True
    )
    customer_email = serializers.EmailField(
        source="order.user.email",
        read_only=True
    )

    class Meta:
        model = Payment
        fields = [
            "id",
            "order",
            "order_number",
            "customer_email",
            "provider",
            "payment_method",
            "transaction_id",
            "amount",
            "currency",
            "status",
            "paid_at",
            "created_at",
        ]
        read_only_fields = fields


class RazorpayPaymentCreateSerializer(PaymentCreateSerializer):

    def validate_payment_method(self, value):
        if value == "COD":
            raise serializers.ValidationError(
                "Cash on delivery cannot be processed through Razorpay."
            )
        return value

    def create(self, validated_data):
        order_id = validated_data.pop("order_id")
        order = Order.objects.get(id=order_id)

        payment = Payment.objects.create(
            order=order,
            provider="RAZORPAY",
            payment_method=validated_data["payment_method"],
            amount=order.total_amount,
            currency="INR",
            status="INITIATED",
        )

        return payment


class RazorpayPaymentVerificationSerializer(serializers.Serializer):
    razorpay_order_id = serializers.CharField()
    razorpay_payment_id = serializers.CharField()
    razorpay_signature = serializers.CharField()
