import uuid
from django.db import models
from django.conf import settings
from accounts.models import User
from django.utils import timezone

class UserNotificationSettings(models.Model):
    user = models.OneToOneField(
        User, 
        on_delete=models.CASCADE, 
        related_name='notification_settings'
    )
    is_notify_me = models.BooleanField(default=True)
    
  
class Notification(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    
    # The user receiving the notification
    recipient = models.ForeignKey(
        User, 
        on_delete=models.CASCADE, 
        related_name='notifications'
    )
    
    # Notification categories (helps frontend filtering/styling)
    class NotificationType(models.TextChoices):
        ORDER_UPDATE = 'ORDER_UPDATE', 'Order Update'
        DELIVERY_TASK = 'DELIVERY_TASK', 'Delivery Task'
        PAYMENT = 'PAYMENT', 'Payment'
        SYSTEM = 'SYSTEM', 'System Alert'
        PROMOTION = 'PROMOTION', 'Promotion'

    notification_type = models.CharField(
        max_length=20, 
        choices=NotificationType.choices,
        default=NotificationType.SYSTEM
    )
    
    # General fields for UI display
    title = models.CharField(max_length=255)
    message = models.TextField()
    
    # The JSON payload (flexible data)
    # Store IDs, deep-links, or extra metadata here
    data = models.JSONField(default=dict, blank=True)
    
    # Status tracking
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['recipient', 'is_read']),
            models.Index(fields=['notification_type']),
        ]

    def __str__(self):
        return f"{self.notification_type} for {self.recipient.email}"