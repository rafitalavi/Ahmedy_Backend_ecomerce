from rest_framework import serializers

from user_locations.models import DeliveryLiveLocation
from rest_framework import serializers

class DeliveryLocationUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = DeliveryLiveLocation
        fields = ['latitude', 'longitude']