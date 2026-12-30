from rest_framework import serializers
from orders.models import Order
from .models import Shipment, ShipmentStatusHistory
from django.utils import timezone

class ShipmentCreateSerializer(serializers.ModelSerializer):

    order_id = serializers.IntegerField(write_only=True)

    class Meta:
        model = Shipment
        fields = [
            "id",
            "order_id",
            "carrier",
            "tracking_number",
            "tracking_url",
            "status",
            "shipped_at",
            "estimated_delivery_at",
            "delivered_at",
            "created_at",
            "updated_at",
        ]

        read_only_fields = [
            "id",
            "status",
            "shipped_at",
            "delivered_at",
            "created_at",
            "updated_at",
        ]

    def validate_order_id(self, value):
        try:
            order = Order.objects.get(id=value)
        except Order.DoesNotExist:
            raise serializers.ValidationError("Order does not exist.")

        if Shipment.objects.filter(order=order).exists():
            raise serializers.ValidationError(
                "A shipment already exists for this order."
            )

        if order.status in ["CANCELLED", "REFUNDED"]:
            raise serializers.ValidationError(
                "Cannot create shipment for a cancelled or refunded order."
            )

        return value

    def create(self, validated_data):
        order_id = validated_data.pop("order_id")
        order = Order.objects.get(id=order_id)

        return Shipment.objects.create(
            order=order,
            **validated_data
        )

class ShipmentUpdateSerializer(serializers.ModelSerializer):

    class Meta:
        model = Shipment
        fields = [
            "carrier",
            "tracking_number",
            "tracking_url",
            "status",
            "shipped_at",
            "estimated_delivery_at",
            "delivered_at",
        ]

    def validate(self, attrs):
        instance = self.instance
        new_status = attrs.get("status", instance.status)

        allowed_transitions = {
            "PENDING": ["PACKED", "CANCELLED"],
            "PACKED": ["SHIPPED", "CANCELLED"],
            "SHIPPED": ["IN_TRANSIT", "FAILED"],
            "IN_TRANSIT": ["OUT_FOR_DELIVERY", "FAILED", "RETURNED"],
            "OUT_FOR_DELIVERY": ["DELIVERED", "FAILED"],
            "FAILED": ["IN_TRANSIT", "RETURNED"],
            "DELIVERED": [],
            "RETURNED": [],
            "CANCELLED": [],
        }

        if new_status != instance.status:
            if new_status not in allowed_transitions.get(instance.status, []):
                raise serializers.ValidationError({
                    "status": (
                        f"Cannot change shipment status "
                        f"from {instance.status} to {new_status}."
                    )
                })

        return attrs

    def update(self, instance, validated_data):
        new_status = validated_data.get("status", instance.status)

        if new_status == "SHIPPED" and instance.shipped_at is None:
            instance.shipped_at = timezone.now()

        if new_status == "DELIVERED" and instance.delivered_at is None:
            instance.delivered_at = timezone.now()

        return super().update(instance, validated_data)

class ShipmentStatusHistorySerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(
        source="get_status_display",
        read_only=True
    )

    class Meta:
        model = ShipmentStatusHistory
        fields = [
            "id",
            "status",
            "status_display",
            "description",
            "created_at",
        ]
        
class ShipmentTrackingSerializer(serializers.ModelSerializer):

    order_number = serializers.CharField(
        source="order.order_number",
        read_only=True
    )

    status_history = ShipmentStatusHistorySerializer(
        many=True,
        read_only=True
    )

    class Meta:
        model = Shipment
        fields = [
            "order_number",
            "carrier",
            "tracking_number",
            "tracking_url",
            "status",
            "shipped_at",
            "estimated_delivery_at",
            "delivered_at",
            "created_at",
            "updated_at",
            "status_history",
        ]

class ShipmentStatusHistorySerializer(serializers.ModelSerializer):

    status_display = serializers.CharField(
        source="get_status_display",
        read_only=True
    )

    class Meta:
        model = ShipmentStatusHistory
        fields = [
            "id",
            "status",
            "status_display",
            "description",
            "created_at",
        ]

class AdminShipmentListSerializer(serializers.ModelSerializer):
    order_number = serializers.CharField(
        source="order.order_number",
        read_only=True
    )

    class Meta:
        model = Shipment
        fields = [
            "id",
            "order",
            "order_number",
            "carrier",
            "tracking_number",
            "tracking_url",
            "status",
            "shipped_at",
            "estimated_delivery_at",
            "delivered_at",
            "created_at",
            "updated_at",
        ]