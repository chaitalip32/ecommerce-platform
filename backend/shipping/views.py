from rest_framework.generics import CreateAPIView, UpdateAPIView, ListAPIView
from rest_framework.permissions import IsAdminUser, IsAuthenticated
from .models import Shipment, ShipmentStatusHistory
from .serializers import ShipmentCreateSerializer, ShipmentUpdateSerializer, ShipmentTrackingSerializer, AdminShipmentListSerializer
from rest_framework.views import APIView
from orders.models import Order
from rest_framework.response import Response
from rest_framework import status
from django.db import transaction
from rest_framework.filters import SearchFilter, OrderingFilter
from django_filters.rest_framework import DjangoFilterBackend

class CreateShipmentView(CreateAPIView):
    queryset = Shipment.objects.all()
    serializer_class = ShipmentCreateSerializer
    permission_classes = [IsAdminUser]

    def perform_create(self, serializer):
        shipment = serializer.save()

        ShipmentStatusHistory.objects.create(
            shipment=shipment,
            status=shipment.status,
            description="Shipment created."
        )

class UpdateShipmentView(UpdateAPIView):
    queryset = Shipment.objects.select_related("order").all()
    serializer_class = ShipmentUpdateSerializer
    permission_classes = [IsAdminUser]

    def perform_update(self, serializer):
        old_status = serializer.instance.status

        with transaction.atomic():
            shipment = serializer.save()

            if old_status != shipment.status:
                ShipmentStatusHistory.objects.create(
                    shipment=shipment,
                    status=shipment.status,
                    description=f"Shipment status changed from {old_status} to {shipment.status}."
                )

class CustomerShipmentTrackingView(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request, order_id):

        try:
            order = Order.objects.get(
                id=order_id,
                user=request.user
            )

        except Order.DoesNotExist:
            return Response(
                {"error": "Order not found."},
                status=status.HTTP_404_NOT_FOUND
            )

        try:
            shipment = Shipment.objects.get(order=order)

        except Shipment.DoesNotExist:
            return Response(
                {"error": "Shipment has not been created for this order yet."},
                status=status.HTTP_404_NOT_FOUND
            )

        serializer = ShipmentTrackingSerializer(shipment)

        return Response(serializer.data)

class AdminShipmentListView(ListAPIView):
    queryset = Shipment.objects.select_related("order").all()

    serializer_class = AdminShipmentListSerializer

    permission_classes = [IsAdminUser]

    filter_backends = [
        DjangoFilterBackend,
        SearchFilter,
        OrderingFilter
    ]

    filterset_fields = ["status"]

    search_fields = [
        "tracking_number",
        "order__order_number",
    ]

    ordering_fields = [
        "created_at",
        "updated_at",
    ]

    ordering = ["-created_at"]