from django.db import models

# Create your models here.
import uuid, string, secrets
from django.db import models
from django.utils.timezone import now

class EcommerceOrder(models.Model):
    class OrderStatus(models.TextChoices):
        PENDING = 'PENDING', 'Pending'
        CONFIRMED = 'CONFIRMED', 'Confirmed'
        PROCESSING = 'PROCESSING', 'Processing'
       
        SHIPPED = 'SHIPPED', 'Shipped'
        DELIVERED = 'DELIVERED', 'Delivered'
        CANCELLED = 'CANCELLED', 'Cancelled'

    order_id = models.CharField(max_length=20, unique=True, editable=False)
    customer = models.ForeignKey('accounts.User', on_delete=models.CASCADE, related_name='orders')
    merchant = models.ForeignKey('accounts.MerchantProfile', on_delete=models.CASCADE, related_name='orders')
    
    # Financial snapshots
    subtotal = models.DecimalField(max_digits=12, decimal_places=2)
    delivery_fee = models.DecimalField(max_digits=10, decimal_places=2)
    total_amount = models.DecimalField(max_digits=12, decimal_places=2)
    shipping_address = models.TextField(blank=True)
    
    # Security OTPs (Two-factor verification)
    receiver_otp = models.CharField(max_length=6, blank=True, help_text="OTP for the customer to provide")
    merchant_otp = models.CharField(max_length=6, blank=True, help_text="OTP for the merchant/driver to verify")
    
    status = models.CharField(max_length=20, choices=OrderStatus.choices, default=OrderStatus.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)
    is_paid = models.BooleanField(default=False)

    def save(self, *args, **kwargs):
        if not self.order_id:
            # Generate Standardized ID: ORD-20260429-X8Y9
            self.order_id = f"ORD-{now().strftime('%Y%m%d')}-{secrets.token_hex(3).upper()}"
        if not self.receiver_otp:
            self.receiver_otp = str(secrets.randbelow(899999) + 100000)
        if not self.merchant_otp:
            self.merchant_otp = str(secrets.randbelow(899999) + 100000)
        super().save(*args, **kwargs)

class EcommerceOrderItem(models.Model):
    order = models.ForeignKey(EcommerceOrder, related_name='items', on_delete=models.CASCADE)
    product = models.ForeignKey('ecommerce_app.Product', on_delete=models.SET_NULL, null=True)
    
    # Track specific variant choices
    variant = models.ForeignKey('ecommerce_app.ProductVariant', on_delete=models.SET_NULL, null=True, blank=True)
    color = models.ForeignKey('ecommerce_app.Color', on_delete=models.SET_NULL, null=True, blank=True)
    
    quantity = models.PositiveIntegerField(default=1)
    price_at_purchase = models.DecimalField(max_digits=10, decimal_places=2)
    
    # Per-product note (e.g., "Gift wrap this item")
    customer_note = models.TextField(null=True, blank=True)

    def __str__(self):
        variant_info = f" ({self.variant})" if self.variant else ""
        return f"{self.product.name}{variant_info} x {self.quantity}"
    
class EcommerceFinancialTransaction(models.Model):
    order = models.OneToOneField(EcommerceOrder, on_delete=models.CASCADE, related_name='ledger')
    
    # 1. Platform Cut (Site Charge from Merchant)
    # Calculated from your CommissionConfig PERCENTAGE or FIXED
    site_commission_from_merchant = models.DecimalField(max_digits=10, decimal_places=2)
    
    # 2. Delivery Charge Distribution
    # The full charge paid by the user
    total_delivery_charge = models.DecimalField(max_digits=10, decimal_places=2)
    # Platform commission on the delivery fee
    site_delivery_commission = models.DecimalField(max_digits=10, decimal_places=2)
    # What the Delivery Boy actually gets (after site cut, if any)
    delivery_boy_net_earnings = models.DecimalField(max_digits=10, decimal_places=2)
    
    # 3. Final Merchant Net
    # (Subtotal - Site Commission)
    merchant_net_payout = models.DecimalField(max_digits=10, decimal_places=2)


    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    
class MpesaPayment(models.Model):
    order = models.OneToOneField(EcommerceOrder, on_delete=models.CASCADE, related_name='payment_record')
    
    # M-Pesa specific identifiers
    merchant_request_id = models.CharField(max_length=100, unique=True)
    checkout_request_id = models.CharField(max_length=100, unique=True)
    
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    phone_number = models.CharField(max_length=15)
    
    # Tracking the response from Safaricom
    mpesa_receipt_number = models.CharField(max_length=50, null=True, blank=True)
    is_successful = models.BooleanField(default=False)
    raw_callback_data = models.JSONField(null=True, blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Payment for {self.order.order_id} - {self.mpesa_receipt_number}"
    
    
class UserPayout(models.Model):
    class PayoutRole(models.TextChoices):
        MERCHANT = 'MERCHANT', 'Merchant'
        DELIVERY = 'DELIVERY', 'Delivery Boy'

    user = models.ForeignKey('accounts.User', on_delete=models.CASCADE, related_name='payouts')
    order_transaction = models.ForeignKey(EcommerceFinancialTransaction, on_delete=models.CASCADE)
    
    role = models.CharField(max_length=10, choices=PayoutRole.choices)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    
    # Reference for the B2C transfer (Business to Customer)
    transaction_reference = models.CharField(max_length=100, help_text="M-Pesa B2C Ref Number")
    
    is_completed = models.BooleanField(default=False)
    paid_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Payout of {self.amount} to {self.user.email} ({self.role})"
    
