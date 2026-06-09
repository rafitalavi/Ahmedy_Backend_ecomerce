from django.urls import path

from .views import (
    BusManagerAPIView, TripManagerAPIView, CustomerBusReviewAPIView,
    MerchantReviewManagerAPIView, CustomerReviewListView, CustomerTripDiscoveryAPIView,
    CustomerTripDetailAPIView, BusMerchantDashboardAPIView, BusMerchantBookingListAPIView,
    BusMerchantBookingDetailAPIView, BusMerchantBookingStatusUpdateAPIView ,BusToggleActiveView
)

urlpatterns = [
    # Merchant Dashboard and Booking Management
    path('merchant/dashboard/', BusMerchantDashboardAPIView.as_view(), name='bus-merchant-dashboard'),
    path('merchant/bookings/', BusMerchantBookingListAPIView.as_view(), name='bus-merchant-booking-list'),
    path('merchant/bookings/<str:booking_id>/', BusMerchantBookingDetailAPIView.as_view(), name='bus-merchant-booking-detail'),
    path('merchant/bookings/<str:booking_id>/status/', BusMerchantBookingStatusUpdateAPIView.as_view(), name='bus-merchant-booking-status-update'),

    # Fleet & Trip Manager APIs
    path('buses/', BusManagerAPIView.as_view(), name='bus-list-create'),
    path('buses/<int:pk>/', BusManagerAPIView.as_view(), name='bus-detail-update-delete'),
    path('trips/', TripManagerAPIView.as_view(), name='trip-list-create'),
    path('trips/<int:pk>/', TripManagerAPIView.as_view(), name='trip-detail-update-delete'),
    path('buses/<int:pk>/toggle-active/', BusToggleActiveView.as_view(), name='bus-toggle-active'),
    
    # Reviews
    path('customer-reviews/', CustomerBusReviewAPIView.as_view(), name='customer-review-list'),
    path('customer-reviews/<int:pk>/', CustomerBusReviewAPIView.as_view(), name='customer-review-detail'),  
    path('merchant-reviews/', MerchantReviewManagerAPIView.as_view(), name='merchant-review-list'),
    path('merchant-reviews/<int:pk>/', MerchantReviewManagerAPIView.as_view(), name='merchant-review-detail'),
    path('merchant-reviews/list/<uuid:merchant_id>/', CustomerReviewListView.as_view(), name='merchant-review-list-view'),
    
    # Customer Trip Discovery
    path('customer/trips/', CustomerTripDiscoveryAPIView.as_view(), name='customer-trip-discovery'),
    path('customer/trips/<int:pk>/', CustomerTripDetailAPIView.as_view(), name='customer-trip-detail'),
]