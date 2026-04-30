from django.urls import path
from .views import CreateOrderView, MpesaCallbackView

urlpatterns = [
    # Endpoint for the mobile app to checkout
    path('ecommerce/create/', CreateOrderView.as_view(), name='create-order'),
    
    # Public endpoint for Safaricom to send payment results
    path('mpesa/callback/', MpesaCallbackView.as_view(), name='mpesa-callback'),
]