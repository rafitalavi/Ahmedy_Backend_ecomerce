# fcm_token_app/views.py
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from .models import FCMDevice
from .serializers import FCMDeviceSerializer

class FCMDeviceView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        """Register or update an FCM token for the authenticated user."""
        serializer = FCMDeviceSerializer(data=request.data)
        if serializer.is_valid():
            token = serializer.validated_data['device_token']
            device_type = serializer.validated_data['device_type']
            
            # This ensures that if the token already exists, it updates the owner 
            # (e.g., if a different user logs into the same device)
            device, created = FCMDevice.objects.update_or_create(
                device_token=token,
                defaults={
                    'user': request.user,
                    'device_type': device_type
                }
            )
            
            message = "Device registered successfully" if created else "Device updated successfully"
            return Response({"detail": message}, status=status.HTTP_200_OK)
            
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request):
        """Delete an FCM token when a user logs out or opts out."""
        token = request.data.get('device_token')
        
        if not token:
            return Response(
                {"device_token": ["This field is required to delete a device."]}, 
                status=status.HTTP_400_BAD_REQUEST
            )
            
        try:
            # Find the token and make sure it belongs to the logged-in user
            device = FCMDevice.objects.get(device_token=token, user=request.user)
            device.delete()
            return Response({"detail": "Device removed successfully"}, status=status.HTTP_204_NO_CONTENT)
        except FCMDevice.DoesNotExist:
            return Response(
                {"detail": "Device token not found for this user."}, 
                status=status.HTTP_404_NOT_FOUND
            )