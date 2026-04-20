
from django.db import models
import uuid
from accounts.models import MerchantProfile

class RoomCategory(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    merchant = models.ForeignKey(
        'accounts.MerchantProfile', 
        on_delete=models.CASCADE, 
        related_name='room_categories'
    )
    name = models.CharField(max_length=100)
    cost_per_day = models.DecimalField(max_digits=10, decimal_places=2)
    thumbnail = models.ImageField(upload_to='rooms/thumbnails/', null=True, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)  

    def __str__(self):
        return self.name
class RoomCategoryExtraImage(models.Model):
    category = models.ForeignKey(
        RoomCategory, 
        on_delete=models.CASCADE, 
        related_name='extra_images'
    )
    image = models.ImageField(upload_to='rooms/extras/')

    def __str__(self):
        return f"Extra image for {self.category.name}"
    

class Room(models.Model):
    category = models.ForeignKey(RoomCategory, related_name='rooms', on_delete=models.CASCADE)
    room_number_or_name = models.CharField(max_length=50)
    max_persons = models.IntegerField(default=1)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    def __str__(self):
        return f"{self.room_number_or_name} - {self.category.name}"
    
class HotelReview(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    marchent = models.ForeignKey('accounts.MerchantProfile', related_name='hotel_reviews', on_delete=models.CASCADE)
    user = models.ForeignKey('accounts.User', related_name='hotel_reviews', on_delete=models.CASCADE)
    rating = models.IntegerField()
    comment = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Review by {self.user.full_name} for {self.marchent.shop_name}"