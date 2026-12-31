
from django.contrib import admin
from .models import Coupon, CouponUsage


@admin.register(Coupon)
class CouponAdmin(admin.ModelAdmin):
    list_display = (
        "code",
        "discount_type",
        "discount_value",
        "minimum_order_amount",
        "maximum_discount",
        "usage_limit",
        "per_user_limit",
        "is_active",
        "starts_at",
        "expires_at",
    )

    list_filter = (
        "discount_type",
        "is_active",
    )

    search_fields = (
        "code",
        "description",
    )

    ordering = ("-created_at",)


@admin.register(CouponUsage)
class CouponUsageAdmin(admin.ModelAdmin):
    list_display = (
        "coupon",
        "user",
        "order",
        "discount_amount",
        "used_at",
    )

    list_filter = ("coupon",)

    search_fields = (
        "coupon__code",
        "user__email",
        "order__order_number",
    )

    readonly_fields = ("used_at",)
