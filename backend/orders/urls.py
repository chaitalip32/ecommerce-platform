from django.urls import path
from .views import CheckoutView, CustomerOrderListView, CustomerOrderDetailView, CancelOrderView, AdminUpdateOrderStatusView, OrderTrackingView

urlpatterns =[
    path("checkout/",CheckoutView.as_view(), name="checkout"), 
    path("", CustomerOrderListView.as_view(), name="customer-orders"),
    path("<int:pk>/", CustomerOrderDetailView.as_view(), name="customer-order-details"),
    path("<int:pk>/cancel/", CancelOrderView.as_view(), name="cancel-order"),
    path("<int:pk>/status/", AdminUpdateOrderStatusView.as_view(), name="admin-update-order-status"),
    path("<int:pk>/tracking/",OrderTrackingView.as_view(),name="order-tracking"
),
]