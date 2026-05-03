
from django.db import models
import uuid
from accounts.models import MerchantProfile
from datetime import time
from django.utils import timezone



class HotelCheckInCheckoutable(models.Model):
    hotel = models.OneToOneField( # Changed to OneToOne if each hotel has only one policy
        MerchantProfile, 
        on_delete=models.CASCADE, 
        related_name='checkin_policy'
    )
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    
    # Global times for this hotel
    standard_check_in_time = models.TimeField(default=time(14, 0))
    standard_check_out_time = models.TimeField(default=time(11, 0))
    
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Policy for {self.hotel.name}: {self.standard_check_in_time} / {self.standard_check_out_time}"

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


class RoomAvailability(models.Model):
    """
    Tracks room availability for each day.
    Helps prevent double-booking and manage inventory.
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    room = models.ForeignKey(Room, on_delete=models.CASCADE, related_name='availability')
    date = models.DateField()  # The date for which this availability applies
    available_count = models.PositiveIntegerField(default=1)  # Number of rooms available on this date
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('room', 'date')
        ordering = ['date']
        indexes = [
            models.Index(fields=['room', 'date']),
            models.Index(fields=['date']),
        ]

    def __str__(self):
        return f"{self.room.room_number_or_name} - {self.date}"


class RoomBookingDetails(models.Model):
    """
    Stores detailed booking information linked to HotelBookingOrder items.
    Represents individual room assignments within a booking.
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    # This will be linked to HotelBookingOrderItem (defined in orders app)
    category = models.ForeignKey(
        RoomCategory, 
        on_delete=models.PROTECT,
        related_name='booking_details'
    )
    room = models.ForeignKey(
        Room,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='booking_details'
    )
    check_in_date = models.DateField()
    check_out_date = models.DateField()
    number_of_nights = models.PositiveIntegerField()
    number_of_guests = models.PositiveIntegerField(default=1)
    
    # Price tracking
    nightly_rate = models.DecimalField(max_digits=10, decimal_places=2)
    total_room_cost = models.DecimalField(max_digits=12, decimal_places=2)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-check_in_date']
        indexes = [
            models.Index(fields=['check_in_date', 'check_out_date']),
        ]

    def __str__(self):
        return f"{self.category.name} ({self.check_in_date} → {self.check_out_date})"

    def save(self, *args, **kwargs):
        # Calculate number of nights
        from datetime import datetime
        if isinstance(self.check_in_date, str):
            self.check_in_date = datetime.strptime(self.check_in_date, '%Y-%m-%d').date()
        if isinstance(self.check_out_date, str):
            self.check_out_date = datetime.strptime(self.check_out_date, '%Y-%m-%d').date()
        
        self.number_of_nights = (self.check_out_date - self.check_in_date).days
        if self.number_of_nights <= 0:
            raise ValueError("Check-out date must be after check-in date")
        
        # Calculate total cost
        self.total_room_cost = self.nightly_rate * self.number_of_nights
        super().save(*args, **kwargs)