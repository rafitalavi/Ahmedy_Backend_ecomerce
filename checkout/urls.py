from django.urls import path
from .views import CartManagerAPIView
urlpatterns = [
    path('cart/', CartManagerAPIView.as_view(), name='cart-manager'),
    
]
