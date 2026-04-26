from django.urls import path
from .views import BusManagerAPIView ,TripManagerAPIView


urlpatterns = [
    path('buses/', BusManagerAPIView.as_view(), name='bus-list-create'),
    path('buses/<int:pk>/', BusManagerAPIView.as_view(), name='bus-detail-update-delete'),
    path('trips/', TripManagerAPIView.as_view(), name='trip-list-create'),
    path('trips/<int:pk>/', TripManagerAPIView.as_view(), name='trip-detail-update-delete'),
]