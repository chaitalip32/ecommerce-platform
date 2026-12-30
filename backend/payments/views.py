import uuid

from django.db import transaction
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from rest_framework.views import APIView
from rest_framework.generics import CreateAPIView, RetrieveAPIView, ListAPIView
from rest_framework.permissions import IsAuthenticated,IsAdminUser

from .models import Payment
from .serializers import PaymentCreateSerializer, PaymentDetailSerializer, AdminPaymentListSerializer
from rest_framework import filters

class PaymentCreateView(CreateAPIView):
    serializer_class = PaymentCreateSerializer
    permission_classes = [IsAuthenticated]


class DummyPaymentSuccessView(APIView):
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def post(self, request, pk):
        try:
            payment = Payment.objects.select_for_update().get(
                pk=pk,
                order__user=request.user
            )
        except Payment.DoesNotExist:
            return Response(
                {"error": "Payment not found."},
                status=status.HTTP_404_NOT_FOUND
            )

        if payment.status not in ["INITIATED", "PENDING"]:
            return Response(
                {"error": "This payment cannot be processed."},
                status=status.HTTP_400_BAD_REQUEST
            )

        order = payment.order

        if order.payment_status == "PAID":
            return Response(
                {"error": "This order has already been paid."},
                status=status.HTTP_400_BAD_REQUEST
            )

        payment.status = "SUCCESS"
        payment.transaction_id = f"DUMMY-{uuid.uuid4().hex[:16].upper()}"
        payment.paid_at = timezone.now()
        payment.gateway_response = {
            "provider": "DUMMY",
            "message": "Payment successful",
            "simulated": True
        }
        payment.save()

        order.payment_status = "PAID"
        order.save(update_fields=["payment_status", "updated_at"])

        return Response(
            {
                "message": "Payment successful.",
                "payment_id": payment.id,
                "transaction_id": payment.transaction_id,
                "payment_status": payment.status,
                "order_payment_status": order.payment_status
            },
            status=status.HTTP_200_OK
        )


class DummyPaymentFailureView(APIView):
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def post(self, request, pk):
        try:
            payment = Payment.objects.select_for_update().get(
                pk=pk,
                order__user=request.user
            )
        except Payment.DoesNotExist:
            return Response(
                {"error": "Payment not found."},
                status=status.HTTP_404_NOT_FOUND
            )

        if payment.status not in ["INITIATED", "PENDING"]:
            return Response(
                {"error": "This payment cannot be processed."},
                status=status.HTTP_400_BAD_REQUEST
            )

        payment.status = "FAILED"
        payment.gateway_response = {
            "provider": "DUMMY",
            "message": "Payment failed",
            "reason": "Simulated payment failure",
            "simulated": True
        }
        payment.save(update_fields=[
            "status",
            "gateway_response",
            "updated_at"
        ])

        order = payment.order

        # Mark the order failed only if no other active or successful
        # payment attempt exists.
        has_other_active = order.payments.exclude(pk=payment.pk).filter(
            status__in=["INITIATED", "PENDING", "SUCCESS"]
        ).exists()

        if not has_other_active and order.payment_status != "PAID":
            order.payment_status = "FAILED"
            order.save(update_fields=["payment_status", "updated_at"])

        return Response(
            {
                "message": "Payment failed.",
                "payment_id": payment.id,
                "payment_status": payment.status,
                "order_payment_status": order.payment_status
            },
            status=status.HTTP_200_OK
        )


class CustomerPaymentDetailView(RetrieveAPIView):
    serializer_class = PaymentDetailSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Payment.objects.filter(order__user=self.request.user)


class CustomerPaymentHistoryView(ListAPIView):
    serializer_class = PaymentDetailSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Payment.objects.filter(
            order__user=self.request.user
        ).select_related("order").order_by("-created_at")


class AdminPaymentListView(ListAPIView):
    serializer_class = AdminPaymentListSerializer
    permission_classes = [IsAdminUser]

    queryset = Payment.objects.select_related(
        "order",
        "order__user"
    ).all()

    filter_backends = [
        filters.SearchFilter,
        filters.OrderingFilter,
    ]

    search_fields = [
        "transaction_id",
        "order__order_number",
        "order__user__email",
    ]

    ordering_fields = [
        "amount",
        "created_at",
        "paid_at",
        "status",
    ]

    ordering = ["-created_at"]
