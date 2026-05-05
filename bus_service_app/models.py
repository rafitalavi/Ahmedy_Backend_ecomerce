from django.db import models
from accounts.models import MerchantProfile , User
from django.conf import settings

class Bus(models.Model):
    merchant = models.ForeignKey(MerchantProfile, on_delete=models.CASCADE, related_name='buses', null=True, blank=True)
    registration_number = models.CharField(max_length=50, unique=True)
    image = models.ImageField(upload_to='bus_images/', null=True, blank=True)
    total_seats_count = models.PositiveIntegerField() # Total after deletion
    rows = models.PositiveIntegerField()
    columns = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_active = models.BooleanField(default=True)


    def __str__(self):
        return self.registration_number

class Seat(models.Model):
    bus = models.ForeignKey(Bus, related_name='seats', on_delete=models.CASCADE)
    seat_number = models.CharField(max_length=10)  # e.g., "A1", "B2"
    row_index = models.PositiveIntegerField()     # For grid positioning
    column_index = models.PositiveIntegerField()
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['row_index', 'column_index']

    def __str__(self):
        return f"{self.bus.registration_number} - {self.seat_number}"
    


class Trip(models.Model):
    TRIP_STATUS = (
        ('SCHEDULED', 'Scheduled'),
        ('ONGOING', 'Ongoing'),
        ('COMPLETED', 'Completed'),
        ('CANCELLED', 'Cancelled'),
    )
    merchant = models.ForeignKey(MerchantProfile, on_delete=models.CASCADE, related_name='trips')
    bus = models.ForeignKey(Bus, on_delete=models.CASCADE, related_name='trips')
    trip_name = models.CharField(max_length=255,null=True, blank=True)
    price_per_seat = models.DecimalField(max_digits=10, decimal_places=2,null=True, blank=True)
    trip_date = models.DateField()
    approx_required_time = models.CharField(max_length=100,null=True, blank=True)
    approx_distance = models.CharField(max_length=100,null=True, blank=True)
    about_tour = models.TextField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=TRIP_STATUS, default='SCHEDULED')

    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)


    def __str__(self):
        return f"{self.trip_name} ({self.trip_date})"

class TripPoint(models.Model):
    POINT_TYPES = (
        ('PICKUP', 'Pick Up Point'),
        ('DROPOFF', 'Drop Off Point'),
    )
    
    trip = models.ForeignKey(Trip, related_name='points', on_delete=models.CASCADE)
    point_type = models.CharField(max_length=10, choices=POINT_TYPES)
    name = models.CharField(max_length=255,null=True, blank=True) # e.g., "Kazi Dairy"
    time = models.TimeField()               # Specific time for this stop
    latitude = models.FloatField(null=True, blank=True)
    longitude = models.FloatField(null=True, blank=True)
    order = models.PositiveIntegerField(default=0) # To sequence the stops

    class Meta:
        ordering = ['order']

    def __str__(self):
        return f"{self.point_type} - {self.name}"
    
    


class BusMerchantReview(models.Model):
    merchant = models.ForeignKey(MerchantProfile, on_delete=models.CASCADE, related_name='bus_reviews')
    customer = models.ForeignKey(User, on_delete=models.CASCADE, related_name='customer_reviews', null=True, blank=True)
    rating = models.PositiveIntegerField()  # e.g., 1 to 5
    comment = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Review for {self.merchant.business_name} by {self.customer.username}"