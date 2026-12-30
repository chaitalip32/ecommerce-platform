from .models import Shipment, ShipmentStatusHistory
from django.contrib import admin

@admin.register(ShipmentStatusHistory)
class ShipmentStatusHistoryAdmin(admin.ModelAdmin):

    list_display = (
        "id",
        "shipment",
        "status",
        "description",
        "created_at",
    )

    list_filter = ("status",)

    search_fields = (
        "shipment__tracking_number",
        "shipment__order__order_number",
    )

    readonly_fields = ("created_at",)