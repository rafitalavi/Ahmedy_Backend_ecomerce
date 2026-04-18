import uuid
from django.db import models
from accounts.models import MerchantProfile
from django.core.validators import MinValueValidator, MaxValueValidator
from django.conf import settings

class FoodCategory(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    merchant = models.ForeignKey(
        'accounts.MerchantProfile', 
        on_delete=models.CASCADE, 
        related_name='food_categories'
    )
    name = models.CharField(max_length=255)
    description = models.TextField(null=True, blank=True)
    image = models.ImageField(upload_to='food/categories/', null=True, blank=True)
    is_active = models.BooleanField(default=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = "Food Categories"

    def __str__(self):
        return self.name


class Food(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    merchant = models.ForeignKey(
        'accounts.MerchantProfile', 
        on_delete=models.CASCADE, 
        related_name='foods'
    )
    category = models.ForeignKey(
        FoodCategory, 
        on_delete=models.CASCADE, 
        related_name='foods'
    )
    
    name = models.CharField(max_length=255)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    description = models.TextField(null=True, blank=True)
    
    #  "Thumbnail image
    thumbnail = models.ImageField(upload_to='food/thumbnails/')
    
    is_active = models.BooleanField(default=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.name} - {self.merchant.shop_name}"


class FoodExtraImage(models.Model):
    """
    Handles the 3 'Extras' slots seen in your UI.
    """
    food = models.ForeignKey(
        Food, 
        on_delete=models.CASCADE, 
        related_name='extra_images'
    )
    image = models.ImageField(upload_to='food/extras/')

    def __str__(self):
        return f"Extra image for {self.food.name}"
    

class FoodReview(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    food = models.ForeignKey(
        Food, 
        on_delete=models.CASCADE, 
        related_name='reviews'
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, # Points to your Custom User model
        on_delete=models.CASCADE,
        related_name='food_reviews'
    )
    # Rating limited between 1 and 5
    rating = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    comment = models.TextField(null=True, blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        # One user can only review a specific food item once
        unique_together = ('food', 'user')

    def __str__(self):
        return f"{self.rating}* by {self.user.email} for {self.food.name}"