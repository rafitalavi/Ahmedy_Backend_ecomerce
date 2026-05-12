from rest_framework import viewsets, permissions, status
from rest_framework.response import Response

from .serializers import DeliveryLocationUpdateSerializer
from accounts.models import DeliveryProfile
from .models import DeliveryLiveLocation
from .utils import BaseAPIView

class UpdateDeliveryLocationView(BaseAPIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        # 1. Role Check
        if request.user.role != 'DELIVERY':
            return self.send_response(
                success=False, 
                message="Access denied. Only delivery boys can update location.", 
                status_code=status.HTTP_403_FORBIDDEN
            )

        # 2. Validation
        serializer = DeliveryLocationUpdateSerializer(data=request.data)
        if not serializer.is_valid():
            return self.send_response(
                success=False, 
                message="Invalid coordinates.", 
                data=serializer.errors, 
                status_code=status.HTTP_400_BAD_REQUEST
            )

        # 3. Update or Create (The "One User, One Location" logic)
        try:
            profile = request.user.delivery_profile
            location, created = DeliveryLiveLocation.objects.update_or_create(
                delivery_boy=profile,
                defaults={
                    'latitude': serializer.validated_data['latitude'],
                    'longitude': serializer.validated_data['longitude'],
                }
            )
            
            data = {
                "latitude": float(location.latitude),
                "longitude": float(location.longitude),
                "updated_at": location.updated_at
            }
            
            return self.send_response(
                success=True, 
                message="Location updated successfully.", 
                data=data
            )

        except Exception as e:
            return self.send_response(
                success=False, 
                message="Could not update location.", 
                data=str(e), 
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR
            )