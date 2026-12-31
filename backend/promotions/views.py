from rest_framework.generics import ListCreateAPIView, RetrieveUpdateDestroyAPIView
from rest_framework.permissions import IsAdminUser, IsAuthenticated
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework import generics

from .models import Coupon, CouponUsage
from .serializers import CouponSerializer, CouponValidationSerializer, CouponUsageSerializer

class AdminCouponListCreateView(ListCreateAPIView):
    serializer_class = CouponSerializer
    permission_classes = [IsAdminUser]

    queryset = Coupon.objects.all()

class AdminCouponDetailView(RetrieveUpdateDestroyAPIView):
    serializer_class = CouponSerializer
    permission_classes = [IsAdminUser]

    queryset=Coupon.objects.all()


class CouponValidationView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = CouponValidationSerializer(
            data=request.data,
            context={"request": request}
        )

        serializer.is_valid(raise_exception=True)

        coupon = serializer.validated_data["coupon"]
        discount_amount = serializer.validated_data["discount_amount"]

        final_amount = (
            serializer.validated_data["order_amount"]
            - discount_amount
        )

        return Response(
            {
                "message": "Coupon applied successfully.",
                "coupon_code": coupon.code,
                "discount_type": coupon.discount_type,
                "discount_value": coupon.discount_value,
                "order_amount": serializer.validated_data["order_amount"],
                "discount_amount": discount_amount,
                "final_amount": final_amount
            },
            status=status.HTTP_200_OK
        )

class AdminCouponUsageListView(generics.ListAPIView):
    serializer_class = CouponUsageSerializer
    permission_classes = [IsAdminUser]

    queryset = CouponUsage.objects.select_related(
        "coupon",
        "user",
        "order"
    ).all()

    filterset_fields = ["coupon", "user"]
    ordering_fields = ["used_at", "discount_amount"]
    ordering = ["-used_at"]