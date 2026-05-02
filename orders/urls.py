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
    
    # TEST ENDPOINT - Remove before production
    path('test-callback/', test_mpesa_callback, name='test-callback'),
]