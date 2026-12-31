from django.contrib import admin
from .models import Review


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "user",
        "product",
        "rating",
        "title",
        "is_approved",
        "created_at",
    )

    list_filter = ("is_approved", "rating", "created_at")

    search_fields = (
        "user__email",
        "product__name",
        "title",
        "comment",
    )

    readonly_fields = ("created_at", "updated_at")

    ordering = ("-created_at",)