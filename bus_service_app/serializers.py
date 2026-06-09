from rest_framework import serializers
from django.db import transaction
from django.db.models import Avg
from .models import Trip, TripPoint, Bus, Seat, BusMerchantReview
import json

# --- Merchant Management Serializers ---

class SeatSerializer(serializers.ModelSerializer):
    class Meta:
        model = Seat
        fields = ['seat_number', 'row_index', 'column_index']

class BusSerializer(serializers.ModelSerializer):
    seats = SeatSerializer(many=True)

    class Meta:
        model = Bus
        fields = ['id', 'registration_number', 'image', 'total_seats_count', 'rows', 'columns', 'seats' , 'is_active']
        read_only_fields = ['created_at', 'updated_at']

    def to_internal_value(self, data):
        # When sent as multipart/form-data, 'seats' arrives as a JSON string
        if hasattr(data, 'getlist') and isinstance(data.get('seats'), str):
            try:
                data = data.copy()  # make QueryDict mutable
                data['seats'] = json.loads(data['seats'])
            except (json.JSONDecodeError, TypeError):
                pass
        return super().to_internal_value(data)

    @transaction.atomic
    def create(self, validated_data):
        seats_data = validated_data.pop('seats')
        bus = Bus.objects.create(**validated_data)
        # Bulk create for PostgreSQL efficiency
        seat_objs = [Seat(bus=bus, **seat) for seat in seats_data]
        Seat.objects.bulk_create(seat_objs)
        return bus

    @transaction.atomic
    def update(self, instance, validated_data):
        seats_data = validated_data.pop('seats', None)
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()

        if seats_data is not None:
            instance.seats.all().delete()
            seat_objs = [Seat(bus=instance, **seat) for seat in seats_data]
            Seat.objects.bulk_create(seat_objs)
        return instance

class TripPointSerializer(serializers.ModelSerializer):
    class Meta:
        model = TripPoint
        fields = ['id', 'point_type', 'name', 'time', 'latitude', 'longitude', 'order']

class TripSerializer(serializers.ModelSerializer):
    points = TripPointSerializer(many=True)
    merchant = serializers.ReadOnlyField(source='merchant.id')
    bus_image = serializers.ImageField(source='bus.image', read_only=True)

    class Meta:
        model = Trip
        fields = '__all__'

    @transaction.atomic
    def create(self, validated_data):
        points_data = validated_data.pop('points')
        trip = Trip.objects.create(**validated_data)
        point_objs = [TripPoint(trip=trip, **point) for point in points_data]
        TripPoint.objects.bulk_create(point_objs)
        return trip

    @transaction.atomic
    def update(self, instance, validated_data):
        points_data = validated_data.pop('points', None)
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()

        if points_data is not None:
            instance.points.all().delete()
            point_objs = [TripPoint(trip=instance, **point) for point in points_data]
            TripPoint.objects.bulk_create(point_objs)
        return instance

# --- Customer-Facing Serializers ---

class BusMerchantReviewSerializer(serializers.ModelSerializer):
    # These are for DISPLAY only (GET requests)
    customer_name = serializers.ReadOnlyField(source='customer.full_name')
    customer_image = serializers.ImageField(source='customer.profile_picture', read_only=True)

    class Meta:
        model = BusMerchantReview
        # You MUST include 'merchant' here so the customer can send the merchant's ID
        fields = [
            'id', 
            'merchant', 
            'customer_name', 
            'customer_image', 
            'rating', 
            'comment', 
            'created_at'
        ]
        read_only_fields = ['created_at']

    def validate_rating(self, value):
        """Custom validation to ensure ratings are within 1-5 stars"""
        if value < 1 or value > 5:
            raise serializers.ValidationError("Rating must be between 1 and 5.")
        return value

class TripListSerializer(serializers.ModelSerializer):
    bus_image = serializers.ImageField(source='bus.image', read_only=True)
    available_seats = serializers.SerializerMethodField()
    rating = serializers.SerializerMethodField()

    class Meta:
        model = Trip
        fields = [
            'id', 'trip_name', 'bus_image', 'price_per_seat', 
            'trip_date', 'available_seats', 'rating'
        ]

    def get_available_seats(self, obj):
        return f"{obj.bus.total_seats_count:02} (Available)"

    def get_rating(self, obj):
        avg = obj.merchant.bus_reviews.aggregate(Avg('rating'))['rating__avg']
        return round(avg, 1) if avg else 4.0 

class SeatDetailSerializer(serializers.ModelSerializer):
    class Meta:
        model = Seat
        fields = ['id', 'seat_number', 'row_index', 'column_index', 'is_active']

class TripDetailSerializer(serializers.ModelSerializer):
    points = TripPointSerializer(many=True, read_only=True)
    bus_details = serializers.SerializerMethodField()
    merchant_info = serializers.SerializerMethodField()
    
    class Meta:
        model = Trip
        fields = [
            'id', 'trip_name', 'price_per_seat', 'trip_date', 
            'approx_required_time', 'approx_distance', 'about_tour', 
            'status', 'points', 'bus_details', 'merchant_info'
        ]

    def get_bus_details(self, obj):
        from orders.models import BusBookingOrder, BusBookingSeatOrder
        booked_seat_ids = set(BusBookingSeatOrder.objects.filter(
            booking__trip=obj,
            booking__status__in=[
                BusBookingOrder.BookingStatus.PENDING,
                BusBookingOrder.BookingStatus.CONFIRMED,
                BusBookingOrder.BookingStatus.OCCUPIED,
                BusBookingOrder.BookingStatus.COMPLETED
            ]
        ).values_list('seat_id', flat=True))

        seats_data = []
        for seat in obj.bus.seats.all():
            seats_data.append({
                "id": seat.id,
                "seat_number": seat.seat_number,
                "row_index": seat.row_index,
                "column_index": seat.column_index,
                "is_active": seat.is_active,
                "is_booked": seat.id in booked_seat_ids
            })

        return {
            "registration_number": obj.bus.registration_number,
            "image": obj.bus.image.url if obj.bus.image else None,
            "total_seats": obj.bus.total_seats_count,
            "rows": obj.bus.rows,
            "columns": obj.bus.columns,
            "seats": seats_data
        }

    def get_merchant_info(self, obj):
        avg_rating = obj.merchant.bus_reviews.aggregate(Avg('rating'))['rating__avg']
        return {
            "id": obj.merchant.id,
            "shop_name": obj.merchant.shop_name,
            "logo": obj.merchant.logo.url if obj.merchant.logo else None,
            "rating": round(avg_rating or 4.0, 1),
            "total_reviews": obj.merchant.bus_reviews.count()
        }