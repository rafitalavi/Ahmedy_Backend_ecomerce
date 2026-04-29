from django.db import models

# Create your models here.
import uuid, random
from django.db import models
from accounts.models import User
from core import settings

class UserAddress(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='addresses')
    address_label = models.CharField(max_length=50 , null=True, blank=True) # e.g., "Home", "Work"
    full_address = models.TextField()
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True , blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True , blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)