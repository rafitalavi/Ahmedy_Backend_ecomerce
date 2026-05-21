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
        merchant = getattr(self.order, 'merchant', None)
        if merchant:
            parts = [merchant.house_no, merchant.road_street, merchant.area_locality, merchant.city]
            return ", ".join([p for p in parts if p])
        return "N/A"

    @property
    def destination_address(self):
        # Handles 'delivery_address' for Food or 'shipping_address' for Ecommerce
        address_obj = getattr(self.order, 'delivery_address', getattr(self.order, 'shipping_address', None))
        if address_obj:
            if hasattr(address_obj, 'full_address'):
                return address_obj.full_address
            return str(address_obj)
        return "N/A"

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


class TaskActivityLog(models.Model):
    class ActionType(models.TextChoices):
        CANCELED = 'CANCELED', 'Canceled by Courier'
        REJECTED = 'REJECTED', 'Rejected'
        # You can also track ACCEPTED/PICKED_UP here if you want a full audit trail

    task = models.ForeignKey(DeliveryTask, on_delete=models.CASCADE, related_name='activity_logs')
    courier = models.ForeignKey('accounts.User', on_delete=models.CASCADE)
    action = models.CharField(max_length=20, choices=ActionType.choices)
    reason = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.courier.email} - {self.action} - {self.task.task_id}"