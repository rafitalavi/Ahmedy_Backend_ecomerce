from django.db import models
from django.utils.timezone import now
from orders.models import ResturantOrder
import secrets
# Create your models here.
class DeliveryTask(models.Model):
    class TaskStatus(models.TextChoices):
        AVAILABLE = 'AVAILABLE', 'Available for Pickup'
        ACCEPTED = 'ACCEPTED', 'Accepted by Courier'
        PICKED_UP = 'PICKED_UP', 'Picked Up'
        DELIVERED = 'DELIVERED', 'Delivered'
        CANCELLED = 'CANCELLED', 'Cancelled'

    task_id = models.CharField(max_length=25, unique=True, editable=False)
    resturant_order = models.OneToOneField(
        ResturantOrder, 
        on_delete=models.CASCADE, 
        related_name='delivery_job'
    )
    
    # Initially null until a delivery boy assigns it to themselves
    courier = models.ForeignKey(
        'accounts.User', 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True, 
        related_name='my_delivery_tasks'
    )

    status = models.CharField(max_length=20, choices=TaskStatus.choices, default=TaskStatus.AVAILABLE)
    
    # Financials: Pulled from your ResturantFinancialTransaction
    delivery_boy_fee = models.DecimalField(max_digits=10, decimal_places=2, editable=False)

    # Timing
    created_at = models.DateTimeField(auto_now_add=True)
    accepted_at = models.DateTimeField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)

    def save(self, *args, **kwargs):
        if not self.task_id:
            self.task_id = f"TSK-{now().strftime('%Y%m%d')}-{secrets.token_hex(3).upper()}"
        
        # Link the pay from the ledger automatically
        if hasattr(self.resturant_order, 'ledger'):
            self.delivery_boy_fee = self.resturant_order.ledger.delivery_boy_net_earnings
        
        # If a courier is assigned for the first time, set the timestamp
        if self.courier and not self.accepted_at:
            self.accepted_at = now()
            self.status = self.TaskStatus.ACCEPTED
            
        super().save(*args, **kwargs)

    @property
    def restaurant_address(self):
        # Accessing the merchant's physical location
        return self.resturant_order.merchant.shop_address # adjust field name as per your MerchantProfile

    @property
    def customer_address(self):
        # Accessing the delivery address from the order
        return self.resturant_order.delivery_address
    
    
    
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