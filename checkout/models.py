from django.db import models
from accounts.models import User
from countries.models import CountryCurrency
from ecommerce_app.models import Product , ProductVariant, Color
# Create your models here.
# orders/models.py
class CartItem(models.Model):
    user = models.ForeignKey('accounts.User', on_delete=models.CASCADE, related_name='cart_items')
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    variant = models.ForeignKey(ProductVariant, null=True, blank=True, on_delete=models.SET_NULL)
    color = models.ForeignKey(Color, null=True, blank=True, on_delete=models.SET_NULL)

    quantity = models.PositiveIntegerField(default=1)
    instruction = models.CharField(max_length=255, null=True, blank=True) # e.g., "Extra spicy"

    class Meta:
        unique_together = ('user', 'product', 'variant', 'color')
        ordering = ['-id']