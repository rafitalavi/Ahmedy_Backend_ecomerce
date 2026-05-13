from rest_framework.permissions import IsAuthenticated
from .models import Notification , UserNotificationSettings
from .serializers import NotificationSerializer , UserNotificationSettingsSerializer
from .utils import BaseAPIView, StandardResultsSetPagination
from rest_framework import status
from django.shortcuts import get_object_or_404

class NotificationSettingsView(BaseAPIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        """
        Retrieve current notification settings.
        """
        # get_or_create ensures the app doesn't crash if the profile wasn't made yet
        settings, created = UserNotificationSettings.objects.get_or_create(user=request.user)
        serializer = UserNotificationSettingsSerializer(settings)
        
        return self.send_response(
            success=True, 
            message="Settings retrieved", 
            data=serializer.data
        )

    def post(self, request):
        """
        Toggle the 'is_notify_me' status.
        """
        settings, created = UserNotificationSettings.objects.get_or_create(user=request.user)
        
        # Simple Toggle Logic
        settings.is_notify_me = not settings.is_notify_me
        settings.save()
        
        serializer = UserNotificationSettingsSerializer(settings)
        status_text = "enabled" if settings.is_notify_me else "disabled"
        
        return self.send_response(
            success=True, 
            message=f"Notifications {status_text} successfully", 
            data=serializer.data
        )

class NotificationListView(BaseAPIView):
    """
    Handles listing all notifications with pagination and marking all as read.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        # 1. Get the data
        notifications = Notification.objects.filter(recipient=request.user)
        
        # 2. Apply your custom pagination
        paginator = StandardResultsSetPagination()
        page = paginator.paginate_queryset(notifications, request)
        
        if page is not None:
            serializer = NotificationSerializer(page, many=True)
            # Use paginator.get_paginated_response logic or wrap it in your send_response
            return self.send_response(
                success=True,
                message="Notifications retrieved successfully",
                data={
                    "count": paginator.page.paginator.count,
                    "next": paginator.get_next_link(),
                    "previous": paginator.get_previous_link(),
                    "notifications": serializer.data
                }
            )

        serializer = NotificationSerializer(notifications, many=True)
        return self.send_response(success=True, data=serializer.data)

    def patch(self, request):
        """Mark all as read"""
        Notification.objects.filter(recipient=request.user, is_read=False).update(is_read=True)
        return self.send_response(success=True, message="All notifications marked as read")


class NotificationDetailView(BaseAPIView):
    """
    Handles single notification actions (Read/Delete).
    """
    permission_classes = [IsAuthenticated]

    def patch(self, request, notification_id):
        notification = get_object_or_404(Notification, id=notification_id, recipient=request.user)
        notification.is_read = True
        notification.save()
        return self.send_response(success=True, message="Notification marked as read")

    def delete(self, request, notification_id):
        notification = get_object_or_404(Notification, id=notification_id, recipient=request.user)
        notification.delete()
        return self.send_response(success=True, message="Notification deleted", status_code=status.HTTP_204_NO_CONTENT)