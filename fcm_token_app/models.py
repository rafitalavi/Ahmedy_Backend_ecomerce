# fcm_token_app/models.py
from django.conf import settings
from django.db import models

class FCMDevice(models.Model):
    # Fixed 'related_list' to 'related_name' here:
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, 
        on_delete=models.CASCADE, 
        related_name='fcm_devices' 
    )
    device_token = models.TextField(unique=True)
    device_type = models.CharField(
        max_length=20, 
        choices=[('android', 'Android'), ('ios', 'iOS'), ('web', 'Web')]
    )
    created_at = models.DateTimeField(auto_now_add=True)

    # Fixed '__cloned__' to '__str__' here:
    def __str__(self):
        return f"{self.user.username} - {self.device_type}"