from django.contrib import admin
from .models import Cart, CartItem
# Register your models here.

class CartItemInline(admin.TabularInline):
    model = CartItem
    extra=0

@admin.register(Cart)
class CartAdmin(admin.ModelAdmin):
    list_display=(
        "id",
        "user",
        "session_key",
        "status",
        "created_at",
        "updated_at",
    )

    list_filter= ("status",)
    search_fields=("user_email","session_key")
    inlines=[CartItemInline]

@admin.register(CartItem)
class CartItemAdmin(admin.ModelAdmin):
    list_display=(
        "id",
        "cart",
        "variant",
        "quantity",
        "added_at",
    )