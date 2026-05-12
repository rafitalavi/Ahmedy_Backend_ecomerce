from django.urls import path
from .views import UpdateDeliveryLocationView
urlpatterns = [
    path('delivery/', UpdateDeliveryLocationView.as_view(), name='delivery-live-location'),
]