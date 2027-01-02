from django.urls import path
from .views import (
    CustomerPaymentDetailView,
    CustomerPaymentHistoryView,
    PaymentCreateView, 
    RazorpayPaymentCreateView,
    RazorpayPaymentVerificationView,
    DummyPaymentSuccessView, 
    DummyPaymentFailureView,
    AdminPaymentListView,
)
urlpatterns = [
    path("create/", PaymentCreateView.as_view(), name="payment-create"),
    path("<int:pk>/simulate-success/", DummyPaymentSuccessView.as_view(),name="dummy-payment-success"),
    path("<int:pk>/simulate-failure/",DummyPaymentFailureView.as_view(),name="dummy-payment-failure"),
    path("history/", CustomerPaymentHistoryView.as_view(), name="payment-history"),
    path("<int:pk>/", CustomerPaymentDetailView.as_view(), name="payment-detail"),
    path("admin/", AdminPaymentListView.as_view(), name="admin-payment-list"),
    path("razorpay/create/", RazorpayPaymentCreateView.as_view(),name="razorpay-payment-create"),
    path("<int:pk>/razorpay/verify/",RazorpayPaymentVerificationView.as_view(),name="razorpay-payment-verify"),
]