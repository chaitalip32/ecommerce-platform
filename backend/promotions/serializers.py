
from rest_framework import serializers
from django.utils import timezone
from .models import Coupon, CouponUsage


class CouponSerializer(serializers.ModelSerializer):

    class Meta:
        model = Coupon
        fields = [
            "id",
            "code",
            "description",
            "discount_type",
            "discount_value",
            "minimum_order_amount",
            "maximum_discount",
            "usage_limit",
            "per_user_limit",
            "starts_at",
            "expires_at",
            "is_active",
            "created_at",
        ]

        read_only_fields = ["id", "created_at"]

    def validate_code(self, value):
        value = value.strip().upper()

        queryset = Coupon.objects.filter(code=value)

        if self.instance:
            queryset = queryset.exclude(pk=self.instance.pk)

        if queryset.exists():
            raise serializers.ValidationError(
                "A coupon with this code already exists."
            )

        return value

    def validate(self, attrs):
        discount_type = attrs.get(
            "discount_type",
            getattr(self.instance, "discount_type", None)
        )

        discount_value = attrs.get(
            "discount_value",
            getattr(self.instance, "discount_value", None)
        )

        maximum_discount = attrs.get(
            "maximum_discount",
            getattr(self.instance, "maximum_discount", None)
        )

        starts_at = attrs.get(
            "starts_at",
            getattr(self.instance, "starts_at", None)
        )

        expires_at = attrs.get(
            "expires_at",
            getattr(self.instance, "expires_at", None)
        )

        if discount_type == "PERCENT" and discount_value is not None:
            if discount_value > 100:
                raise serializers.ValidationError({
                    "discount_value":
                    "Percentage discount cannot exceed 100."
                })

        if discount_type == "FIXED" and maximum_discount is not None:
            raise serializers.ValidationError({
                "maximum_discount":
                "Maximum discount is only applicable to percentage coupons."
            })

        if starts_at and expires_at and expires_at <= starts_at:
            raise serializers.ValidationError({
                "expires_at":
                "Expiry date must be later than the start date."
            })

        if self.instance is None and starts_at:
            if starts_at < timezone.now():
                raise serializers.ValidationError({
                    "starts_at":
                    "Coupon start date cannot be in the past."
                })

        return attrs


class CouponUsageSerializer(serializers.ModelSerializer):

    coupon_code = serializers.CharField(
        source="coupon.code",
        read_only=True
    )

    order_number = serializers.CharField(
        source="order.order_number",
        read_only=True
    )

    class Meta:
        model = CouponUsage
        fields = [
            "id",
            "coupon",
            "coupon_code",
            "user",
            "order",
            "order_number",
            "discount_amount",
            "used_at",
        ]

        read_only_fields = fields



class CouponValidationSerializer(serializers.Serializer):
    code = serializers.CharField(max_length=40)
    order_amount = serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        min_value=0.01
    )

    def validate(self, attrs):
        from django.utils import timezone

        code = attrs["code"].strip().upper()
        order_amount = attrs["order_amount"]
        user = self.context["request"].user

        try:
            coupon = Coupon.objects.get(code=code)
        except Coupon.DoesNotExist:
            raise serializers.ValidationError({
                "code": "Invalid coupon code."
            })

        now = timezone.now()

        if not coupon.is_active:
            raise serializers.ValidationError({
                "code": "This coupon is inactive."
            })

        if now < coupon.starts_at:
            raise serializers.ValidationError({
                "code": "This coupon is not active yet."
            })

        if now > coupon.expires_at:
            raise serializers.ValidationError({
                "code": "This coupon has expired."
            })

        if (
            coupon.usage_limit is not None
            and coupon.usages.count() >= coupon.usage_limit
        ):
            raise serializers.ValidationError({
                "code": "This coupon has reached its usage limit."
            })

        if order_amount < coupon.minimum_order_amount:
            raise serializers.ValidationError({
                "order_amount": (
                    f"Minimum order amount is "
                    f"{coupon.minimum_order_amount}."
                )
            })

        # Per-user usage limit
        if user.is_authenticated:
            user_usage_count = coupon.usages.filter(user=user).count()

            if user_usage_count >= coupon.per_user_limit:
                raise serializers.ValidationError({
                    "code": "You have already used this coupon maximum times."
                })

        # Calculate discount
        if coupon.discount_type == "PERCENT":
            discount_amount = (
                order_amount * coupon.discount_value / 100
            )

            if coupon.maximum_discount is not None:
                discount_amount = min(
                    discount_amount,
                    coupon.maximum_discount
                )

        else:
            discount_amount = coupon.discount_value

        # Discount cannot exceed order amount
        discount_amount = min(discount_amount, order_amount)

        attrs["coupon"] = coupon
        attrs["discount_amount"] = discount_amount

        return attrs
