from django.urls import path
from .views import CreateShipmentView, UpdateShipmentView, CustomerShipmentTrackingView, AdminShipmentListView

urlpatterns = [
    path("shipments/create/", CreateShipmentView.as_view(), name="create-shipment"),
    path("shipments/<int:pk>/", UpdateShipmentView.as_view(), name="update-shipment"),
    path("shipments/track/<int:order_id>/", CustomerShipmentTrackingView.as_view(),name="customer-shipment-tracking"),
    path("shipments/", AdminShipmentListView.as_view(), name="admin-shipment-list"),
]