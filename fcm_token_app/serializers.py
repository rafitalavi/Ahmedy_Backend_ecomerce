# fcm_token_app/serializers.py
from rest_framework import serializers
from .models import FCMDevice

class FCMDeviceSerializer(serializers.ModelSerializer):
    """Serializer for FCM Device model."""
    class Meta:
        model = FCMDevice
        fields = ['device_token', 'device_type']