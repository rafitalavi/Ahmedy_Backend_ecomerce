from django.urls import path
from .views import UserAddressListCreateAPIView, UserAddressDetailAPIView
urlpatterns = [
    path('addresses/', UserAddressListCreateAPIView.as_view(), name='useraddress-list-create'),
    path('addresses/<uuid:pk>/', UserAddressDetailAPIView.as_view(), name='useraddress-detail'),
]