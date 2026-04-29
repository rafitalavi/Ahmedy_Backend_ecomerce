from django.db import models

from countries.models import CountryCurrency

# Create your models here.
# accounts/models.py (or a new 'finance' app)

class CommissionConfig(models.Model):
    class FeeType(models.TextChoices):
        PERCENTAGE = 'PERCENTAGE', ('Percentage')
        FIXED = 'FIXED', ('Fixed Amount')

    class TargetType(models.TextChoices):
        MERCHANT_ECOMMERCE = 'ECOMMERCE', ('E-Commerce')
        MERCHANT_RESTAURANT = 'RESTAURANT', ('Restaurant')
        MERCHANT_HOTEL = 'HOTEL', ('Hotel')
        MERCHANT_BUS = 'BUS', ('Bus')
        DELIVERY_BOY = 'DELIVERY', ('Delivery Boy')

    target = models.CharField(
        max_length=20, 
        choices=TargetType.choices, 
        unique=True,
        help_text=("Who does this commission apply to?")
    )
    fee_type = models.CharField(max_length=20, choices=FeeType.choices, default=FeeType.PERCENTAGE)
    value = models.DecimalField(max_digits=10, decimal_places=2, help_text=("The % or flat amount to deduct/pay"))
    
    is_active = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.target} - {self.value} ({self.fee_type})"
    
    
class DeliveryRate(models.Model):
    
    country = models.OneToOneField(
        CountryCurrency, 
        on_delete=models.CASCADE, 
        related_name='delivery_rate_config'
    )
    
    base_price = models.DecimalField(max_digits=10, decimal_places=2)
    rate_per_km = models.DecimalField(max_digits=10, decimal_places=2)
    minimum_total_fee = models.DecimalField(max_digits=10, decimal_places=2)
    
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f"Rates for {self.country.country}"
    
    
