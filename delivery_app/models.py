from django.db import models
from django.utils.timezone import now
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
import secrets

class DeliveryTask(models.Model):
    class TaskStatus(models.TextChoices):
        AVAILABLE = 'AVAILABLE', 'Available for Pickup'
        ACCEPTED = 'ACCEPTED', 'Accepted by Courier'
        PICKED_UP = 'PICKED_UP', 'Picked Up'
        DELIVERED = 'DELIVERED', 'Delivered'
        CANCELLED = 'CANCELLED', 'Cancelled'

    task_id = models.CharField(max_length=25, unique=True, editable=False)
    
    # Generic Foreign Key Setup
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE)
    object_id = models.PositiveIntegerField()
    order = GenericForeignKey('content_type', 'object_id')

    courier = models.ForeignKey(
        'accounts.User', 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True, 
        related_name='my_delivery_tasks'
    )

    status = models.CharField(max_length=20, choices=TaskStatus.choices, default=TaskStatus.AVAILABLE)
    delivery_boy_fee = models.DecimalField(max_digits=10, decimal_places=2, editable=False, default=0.00)

    created_at = models.DateTimeField(auto_now_add=True)
    accepted_at = models.DateTimeField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)

    def save(self, *args, **kwargs):
        if not self.task_id:
            self.task_id = f"TSK-{now().strftime('%Y%m%d')}-{secrets.token_hex(3).upper()}"
        
        # Financial Logic: Check if it's a Restaurant Order (has ledger) or Ecommerce (direct fee)
        if self.order and not self.delivery_boy_fee:
            if hasattr(self.order, 'ledger'):
                self.delivery_boy_fee = self.order.ledger.delivery_boy_net_earnings
            else:
                # Fallback for EcommerceOrder using its own delivery_fee field
                self.delivery_boy_fee = getattr(self.order, 'delivery_fee', 0)
        
        if self.courier and not self.accepted_at:
            self.accepted_at = now()
            self.status = self.TaskStatus.ACCEPTED
            
        super().save(*args, **kwargs)

    @property
    def pickup_address(self):
        # Works for both MerchantProfile (Restaurant) and MerchantProfile (Ecommerce)
        return self.order.merchant.shop_address

    @property
    def destination_address(self):
        # Handles 'delivery_address' for Food or 'shipping_address' for Ecommerce
        return getattr(self.order, 'delivery_address', getattr(self.order, 'shipping_address', 'N/A'))

    def __str__(self):
        return f"{self.task_id} - {self.status}"
    
    
class DeliveryReceipt(models.Model):
    task = models.OneToOneField(DeliveryTask, on_delete=models.CASCADE, related_name='receipt')
    
    # Information about the person who received the food
    receiver_name = models.CharField(max_length=100, help_text="e.g. Customer, Security, Colleague", null=True, blank=True)
    receiver_phone = models.CharField(max_length=15, blank=True, null=True)
    
    # Verification
    is_otp_verified = models.BooleanField(default=False)
    
    # Proof of delivery
    delivery_photo = models.ImageField(upload_to='delivery_proofs/', null=True, blank=True)
    timestamp = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Receipt for {self.task.task_id}"