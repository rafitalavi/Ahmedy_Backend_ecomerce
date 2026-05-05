from django.db import models
from accounts.models import DeliveryProfile
import uuid
# Create your models here.
class DeliveryLiveLocation(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    delivery_boy = models.OneToOneField(
        DeliveryProfile, 
        on_delete=models.CASCADE, 
        related_name='live_location'
    )
    latitude = models.DecimalField(max_digits=9, decimal_places=6)
    longitude = models.DecimalField(max_digits=9, decimal_places=6)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Live: {self.delivery_boy.user.full_name}"