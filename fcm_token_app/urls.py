# fcm_token_app/urls.py
from django.urls import path
from .views import FCMDeviceView

# Ensure this is a list [] and named EXACTLY 'urlpatterns'
urlpatterns = [
    path('devices/', FCMDeviceView.as_view(), name='fcm-device-manage'),
]