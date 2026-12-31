from django.urls import path

from .views import AdminCouponListCreateView, AdminCouponDetailView, CouponValidationView, AdminCouponUsageListView

urlpatterns =[
    path("admin/", AdminCouponListCreateView.as_view(), name="admin-coupon-list-create"),
    path("admin/<int:pk>/", AdminCouponDetailView.as_view(), name="admin-coupon-detail"),
    path("validate/",CouponValidationView.as_view(),name="coupon-validation"),
    path("admin/usages/",AdminCouponUsageListView.as_view(),name="admin-coupon-usages"),
]