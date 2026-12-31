from .models import Order,OrderItem
from accounts.models import Address
from rest_framework import serializers
from accounts.models import Address

class OrderItemSerializer(serializers.ModelSerializer):

    class Meta:
        model = OrderItem
        fields = [
            "id",
            "variant",
            "product_name",
            "sku",
            "variant_name",
            "unit_price",
            "quantity",
            "line_total",
        ]

        read_only_fields =  fields

class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)

    class Meta:
        model=Order

        fields=[
            "id",
            "order_number",
            "user",
            "guest_email",
            "guest_phone",
            "status",
            "payment_status",
            "subtotal",
            "discount_amount",
            "tax_amount",
            "shipping_amount",
            "total_amount",
            "coupon",
            "shipping_address",
            "billing_address",
            "customer_note",
            "items",
            "placed_at",
            "updated_at",
        ]

        read_only_fields= fields

class CheckoutSerializer(serializers.Serializer):

    shipping_address_id = serializers.IntegerField()
    billing_address_id = serializers.IntegerField(required=False)
    customer_note = serializers.CharField(
        required=False,
        allow_blank=True
    )
    coupon_code = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=40
    )

    def validate(self, attrs):
        user = self.context["request"].user

        # Check shipping address belongs to this customer
        if not Address.objects.filter(
            id=attrs["shipping_address_id"],
            user = user
        ).exists():
            raise serializers.ValidationError({
                "shipping_address_id":"Invalid shipping address."
            })

        # check billing address if provided
        billing_id = attrs.get("billing_address_id")

        if billing_id and not Address.objects.filter(
            id=billing_id,
            user=user
        ).exists():
            raise serializers.ValidationError({
                "billing_address_id":"Invalid billing address."
            })
        attrs["coupon_code"] = attrs.get("coupon_code", "").strip().upper()
        return attrs