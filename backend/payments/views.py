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

# razorpay imports:
import logging

from django.conf import settings
from rest_framework.views import APIView

from .serializers import RazorpayPaymentCreateSerializer
from .services.razorpay_service import create_razorpay_order
from razorpay.errors import SignatureVerificationError

from .serializers import RazorpayPaymentVerificationSerializer
from .services.razorpay_service import get_razorpay_client

logger = logging.getLogger(__name__)

class PaymentCreateView(CreateAPIView):
    serializer_class = PaymentCreateSerializer
    permission_classes = [IsAuthenticated]


class RazorpayPaymentCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = RazorpayPaymentCreateSerializer(
            data=request.data,
            context={"request": request}
        )

        serializer.is_valid(raise_exception=True)
        payment = serializer.save()

        try:
            razorpay_order = create_razorpay_order(payment)

        except Exception:
            logger.exception(
                "Razorpay order creation failed for payment %s",
                payment.id
            )

            payment.status = "FAILED"
            payment.gateway_response = {
                "provider": "RAZORPAY",
                "message": "Razorpay order creation failed."
            }
            payment.save(
                update_fields=[
                    "status",
                    "gateway_response",
                    "updated_at"
                ]
            )

            return Response(
                {"error": "Unable to initiate payment. Please try again."},
                status=status.HTTP_502_BAD_GATEWAY
            )

        return Response(
            {
                "message": "Razorpay order created successfully.",
                "payment_id": payment.id,
                "razorpay_order_id": razorpay_order["id"],
                "razorpay_key_id": settings.RAZORPAY_KEY_ID,
                "amount": razorpay_order["amount"],
                "currency": razorpay_order["currency"],
                "payment_status": payment.status
            },
            status=status.HTTP_201_CREATED
        )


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



class RazorpayPaymentVerificationView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        serializer = RazorpayPaymentVerificationSerializer(
            data=request.data
        )
        serializer.is_valid(raise_exception=True)

        razorpay_order_id = serializer.validated_data["razorpay_order_id"]
        razorpay_payment_id = serializer.validated_data["razorpay_payment_id"]
        razorpay_signature = serializer.validated_data["razorpay_signature"]

        # Find only the logged-in user's payment.
        try:
            payment = Payment.objects.select_related("order").get(
                pk=pk,
                order__user=request.user,
                provider="RAZORPAY"
            )
        except Payment.DoesNotExist:
            return Response(
                {"error": "Razorpay payment not found."},
                status=status.HTTP_404_NOT_FOUND
            )

        # Make repeated requests for the same successful payment safe.
        if payment.status == "SUCCESS":
            if payment.transaction_id == razorpay_payment_id:
                return Response(
                    {
                        "message": "Payment already verified.",
                        "payment_status": payment.status,
                        "order_payment_status": payment.order.payment_status
                    },
                    status=status.HTTP_200_OK
                )

            return Response(
                {"error": "This payment has already been completed."},
                status=status.HTTP_400_BAD_REQUEST
            )

        if payment.status != "INITIATED":
            return Response(
                {"error": "This payment cannot be verified."},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Never trust the Order ID supplied by the frontend.
        if razorpay_order_id != payment.razorpay_order_id:
            return Response(
                {"error": "Razorpay Order ID does not match."},
                status=status.HTTP_400_BAD_REQUEST
            )

        client = get_razorpay_client()

        # Verify the Checkout signature.
        try:
            client.utility.verify_payment_signature({
                "razorpay_order_id": payment.razorpay_order_id,
                "razorpay_payment_id": razorpay_payment_id,
                "razorpay_signature": razorpay_signature,
            })
        except SignatureVerificationError:
            return Response(
                {"error": "Invalid Razorpay payment signature."},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Fetch the payment directly from Razorpay.
        try:
            gateway_payment = client.payment.fetch(razorpay_payment_id)
        except Exception:
            return Response(
                {"error": "Unable to fetch payment status from Razorpay."},
                status=status.HTTP_502_BAD_GATEWAY
            )

        # Confirm the payment belongs to our Razorpay Order.
        if gateway_payment["order_id"] != payment.razorpay_order_id:
            return Response(
                {"error": "Payment does not belong to this order."},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Verify amount and currency against our database.
        expected_amount = convert_amount_to_paise(payment.amount)

        if (
            gateway_payment["amount"] != expected_amount
            or gateway_payment["currency"] != payment.currency
        ):
            return Response(
                {"error": "Payment amount or currency mismatch."},
                status=status.HTTP_400_BAD_REQUEST
            )

        # A valid signature alone does not mean the payment is captured.
        if gateway_payment["status"] != "captured":
            return Response(
                {
                    "message": "Payment is not captured yet.",
                    "gateway_status": gateway_payment["status"],
                    "payment_status": payment.status
                },
                status=status.HTTP_202_ACCEPTED
            )

        # Update both records together.
        with transaction.atomic():
            payment = Payment.objects.select_for_update().select_related(
                "order"
            ).get(pk=payment.pk)

            order = payment.order

            # Handle a repeated request or concurrent verification.
            if payment.status == "SUCCESS":
                if payment.transaction_id == razorpay_payment_id:
                    return Response(
                        {
                            "message": "Payment already verified.",
                            "payment_status": payment.status,
                            "order_payment_status": order.payment_status
                        },
                        status=status.HTTP_200_OK
                    )

                return Response(
                    {"error": "This payment has already been completed."},
                    status=status.HTTP_400_BAD_REQUEST
                )

            if payment.status != "INITIATED":
                return Response(
                    {"error": "This payment cannot be verified."},
                    status=status.HTTP_400_BAD_REQUEST
                )

            if order.payment_status == "PAID":
                return Response(
                    {"error": "This order has already been paid."},
                    status=status.HTTP_400_BAD_REQUEST
                )

            if order.payments.filter(status="SUCCESS").exclude(
                pk=payment.pk
            ).exists():
                return Response(
                    {"error": "Another payment has already succeeded."},
                    status=status.HTTP_400_BAD_REQUEST
                )

            payment.status = "SUCCESS"
            payment.transaction_id = razorpay_payment_id
            payment.paid_at = timezone.now()
            payment.gateway_response = {
                "provider": "RAZORPAY",
                "razorpay_order_id": payment.razorpay_order_id,
                "razorpay_payment_id": razorpay_payment_id,
                "gateway_status": gateway_payment["status"],
                "method": gateway_payment.get("method"),
                "captured": True
            }

            payment.save(update_fields=[
                "status",
                "transaction_id",
                "paid_at",
                "gateway_response",
                "updated_at"
            ])

            order.payment_status = "PAID"
            order.save(update_fields=[
                "payment_status",
                "updated_at"
            ])

        return Response(
            {
                "message": "Payment verified successfully.",
                "payment_id": payment.id,
                "transaction_id": payment.transaction_id,
                "payment_status": payment.status,
                "order_payment_status": order.payment_status
            },
            status=status.HTTP_200_OK
        )
