from django.urls import path

from bus_service_app.serializers import BusMerchantReviewSerializer
from .views import BusManagerAPIView ,TripManagerAPIView , CustomerBusReviewAPIView , MerchantReviewManagerAPIView ,CustomerReviewListView ,CustomerTripDiscoveryAPIView ,CustomerTripDetailAPIView


urlpatterns = [
    path('buses/', BusManagerAPIView.as_view(), name='bus-list-create'),
    path('buses/<int:pk>/', BusManagerAPIView.as_view(), name='bus-detail-update-delete'),
    path('trips/', TripManagerAPIView.as_view(), name='trip-list-create'),
    path('trips/<int:pk>/', TripManagerAPIView.as_view(), name='trip-detail-update-delete'),
    path('customer-reviews/', CustomerBusReviewAPIView.as_view(), name='customer-review-list'),
    path('customer-reviews/<int:pk>/', CustomerBusReviewAPIView.as_view(), name='customer-review-detail'),  
    path('merchant-reviews/', MerchantReviewManagerAPIView.as_view(), name='merchant-review-list'),
    path('merchant-reviews/<int:pk>/', MerchantReviewManagerAPIView.as_view(), name='merchant-review-detail'),
    path('merchant-reviews/list/<uuid:merchant_id>/', CustomerReviewListView.as_view(), name='merchant-review-list-view'),
    path('customer/trips/', CustomerTripDiscoveryAPIView.as_view(), name='customer-trip-discovery'),
    path('customer/trips/<int:pk>/', CustomerTripDetailAPIView.as_view(), name='customer-trip-detail'),

]