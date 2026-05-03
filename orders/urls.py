from django.urls import path
from .views import (
    CreateOrderView,
    MpesaCallbackView,
    FoodOrderCreateView,
    test_mpesa_callback,
    BusBookingOrderView,
    CancelOrderRefundView,
    
    MerchantOrderListView,
    MerchantOrderDetailView,
    
    HotelBookingAvailabilityView,
    HotelBookingCreateView,
    HotelBookingListView,
    HotelBookingDetailView,
    HotelBookingCancelView,
)

urlpatterns = [
    # Endpoint for the mobile app to checkout
    path('ecommerce/create/', CreateOrderView.as_view(), name='create-order'),
    
    # Public endpoint for Safaricom to send payment results
    path('mpesa/callback/', MpesaCallbackView.as_view(), name='mpesa-callback'),
    path('food/create/', FoodOrderCreateView.as_view(), name='create-food-order'),
    path('bus/bookings/', BusBookingOrderView.as_view(), name='bus-booking-order'),
    path('cancel-refund/', CancelOrderRefundView.as_view(), name='cancel-order-refund'),
    path('merchant/orders/', MerchantOrderListView.as_view(), name='merchant-order-list'),
    path('merchant/orders/<str:order_id>/', MerchantOrderDetailView.as_view(), name='merchant-order-detail'),
    
    # Hotel Booking Endpoints
    path('hotel/availability/', HotelBookingAvailabilityView.as_view(), name='hotel-availability'),
    path('hotel/bookings/create/', HotelBookingCreateView.as_view(), name='hotel-booking-create'),
    path('hotel/bookings/', HotelBookingListView.as_view(), name='hotel-booking-list'),
    path('hotel/bookings/<str:booking_id>/', HotelBookingDetailView.as_view(), name='hotel-booking-detail'),
    path('hotel/bookings/<str:booking_id>/cancel/', HotelBookingCancelView.as_view(), name='hotel-booking-cancel'),
    
    # TEST ENDPOINT - Remove before production
    path('test-callback/', test_mpesa_callback, name='test-callback'),
]