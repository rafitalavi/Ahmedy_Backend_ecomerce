from django.db import models
from accounts.models import User
class Color(models.Model):
    name = models.CharField(max_length=50) # e.g., "Royal Blue"
    hex_code = models.CharField(max_length=7) # e.g., "#002366"

    def __str__(self):
        return self.name
class Category(models.Model):
    name = models.CharField(max_length=100)
    def __str__(self): return self.name
    
class Product(models.Model):
    merchant = models.ForeignKey('accounts.MerchantProfile', related_name='products', on_delete=models.CASCADE , null=True, blank=True)
    name = models.CharField(max_length=255)
    base_price = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    category = models.ForeignKey(Category, related_name='products', on_delete=models.SET_NULL, null=True)
    

    description = models.TextField()
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    has_variants = models.BooleanField(default=False)
    has_colors = models.BooleanField(default=False)
   
    # Global stock fallback if no variants are added
    total_stock = models.PositiveIntegerField(default=0) 
    thumbnail = models.ImageField(upload_to='products/main/', null=True, blank=True)
    
    # Discount Logic
    is_discountable = models.BooleanField(default=False)
    discount_percent = models.IntegerField(default=0)
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)
    def __str__(self):
        return self.name

class ProductAttribute(models.Model):
    """Generic criteria like Size, Weight, etc."""
    product = models.ForeignKey(Product, related_name='attributes', on_delete=models.CASCADE)
    name = models.CharField(max_length=100) # e.g., "Size"

class AttributeValue(models.Model):
    """Values for generic criteria like 'XL' or '1kg'"""
    attribute = models.ForeignKey(ProductAttribute, related_name='values', on_delete=models.CASCADE)
    value = models.CharField(max_length=100)

class ProductVariant(models.Model):
    """The 'Option' block in your UI"""
    product = models.ForeignKey(Product, related_name='variants', on_delete=models.CASCADE)
    
    # Relationships to the separate models
    color = models.ForeignKey(Color, on_delete=models.SET_NULL, null=True, blank=True)
    other_attributes = models.ManyToManyField(AttributeValue, blank=True)
    
    stock = models.PositiveIntegerField(default=0)


class ProductImage(models.Model):
    product = models.ForeignKey(Product, related_name='images', on_delete=models.CASCADE)
    variant = models.ForeignKey(ProductVariant, related_name='variant_images', on_delete=models.SET_NULL, null=True, blank=True)
    image = models.ImageField(upload_to='products/variants/')

class product_review(models.Model):
    product = models.ForeignKey(Product, related_name='reviews', on_delete=models.CASCADE)
    user = models.ForeignKey('accounts.User', related_name='product_reviews', on_delete=models.CASCADE)
    rating = models.IntegerField()
    comment = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)