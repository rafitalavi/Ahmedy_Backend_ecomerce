from rest_framework import serializers
from .models import (
    RoomCategory, RoomCategoryExtraImage, Room, HotelReview, HotelCheckInCheckoutable,
    RoomAvailability, RoomBookingDetails
)

from accounts.models import MerchantProfile , MerchantBanner

from django.db.models import Avg
class HotelCheckInCheckoutableSerializer(serializers.ModelSerializer):
    hotel_name = serializers.ReadOnlyField(source='hotel.shop_name')

    class Meta:
        model = HotelCheckInCheckoutable
        # 'hotel' is still here so it shows in the response, 
        # but read_only_fields prevents it from being required in the input.
        fields = [
            'id', 'hotel', 'hotel_name', 
            'standard_check_in_time', 
            'standard_check_out_time', 
            'is_active'
        ]
        read_only_fields = ['hotel']
class ExtraImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = RoomCategoryExtraImage
        fields = ['id', 'image']

class RoomCategorySerializer(serializers.ModelSerializer):
    # Nested images for the "Extras" section in your UI
    extra_images = ExtraImageSerializer(many=True, read_only=True)
    # Total rooms count for the "Available: 3" badge in UI
    available_rooms_count = serializers.IntegerField(
        source='rooms.filter(is_active=True).count', 
        read_only=True
    )

    class Meta:
        model = RoomCategory
        fields = [
            'id', 'merchant', 'name', 'cost_per_day', 
            'thumbnail', 'is_active', 'extra_images', 
            'available_rooms_count', 'created_at'
        ]
        read_only_fields = ['id', 'merchant', 'created_at']
        
class RoomSerializer(serializers.ModelSerializer):
    # This allows you to see the category name in GET requests 
    # but still use the ID for POST/PUT
    category_name = serializers.ReadOnlyField(source='category.name')

    class Meta:
        model = Room
        fields = [
            'id', 'category', 'category_name', 'room_number_or_name', 
            'max_persons', 'is_active', 'created_at'
        ]
        read_only_fields = ['id', 'created_at']
        


  
class RoomCategoryDetailSerializer(serializers.ModelSerializer):
    rooms = RoomSerializer(many=True, read_only=True)
    # Nested images for the "Extras" section in your UI
    extra_images = ExtraImageSerializer(many=True, read_only=True)
    # Total rooms count for the "Available: 3" badge in UI
    available_rooms_count = serializers.IntegerField(
        source='rooms.filter(is_active=True).count', 
        read_only=True
    )

    class Meta:
        model = RoomCategory
        fields = [
            'id', 'merchant', 'name', 'cost_per_day', 
            'thumbnail', 'is_active', 'extra_images', 
            'available_rooms_count', 'created_at', 'rooms'
        ]
        read_only_fields = ['id', 'merchant', 'created_at']
        
        
class HotelReviewSerializer(serializers.ModelSerializer):
    user_name = serializers.ReadOnlyField(source='user.full_name')
    merchant_name = serializers.ReadOnlyField(source='marchent.shop_name')

    class Meta:
        model = HotelReview
        fields = [
            'id', 'marchent', 'merchant_name', 'user', 'user_name', 
            'rating', 'comment', 'created_at'
        ]
        read_only_fields = ['id', 'user', 'marchent', 'created_at']
        
        


class MerchantBannerSerializer(serializers.ModelSerializer):
    class Meta:
        model = MerchantBanner
        fields = ['id', 'banner_file']

class HotelListSerializer(serializers.ModelSerializer):
    banners = MerchantBannerSerializer(many=True, read_only=True)
    average_rating = serializers.SerializerMethodField()
    # In a real app, you'd calculate distance based on request lat/long
    distance = serializers.ReadOnlyField(default="2.3km") 

    class Meta:
        model = MerchantProfile
        fields = [
            'id', 'shop_name', 'logo', 'merchant_type', 
            'city', 'average_rating', 'distance', 'banners'
        ]

    def get_average_rating(self, obj):
        avg = obj.hotel_reviews.aggregate(Avg('rating'))['rating__avg']
        return round(avg, 1) if avg else 0.0
    


class HotelDetailSerializer(serializers.ModelSerializer):
    # Using the existing RoomCategorySerializer which already has available_rooms_count
    room_categories = RoomCategorySerializer(many=True, read_only=True)
    banners = MerchantBannerSerializer(many=True, read_only=True)
    average_rating = serializers.SerializerMethodField()
    # distance = serializers.ReadOnlyField(default="2.3km") 

    class Meta:
        model = MerchantProfile
        fields = [
            'id', 'shop_name', 'logo', 'merchant_type', 
            'city', 'average_rating', 'banners',
            'room_categories'  # This adds the categories + room counts
        ]

    def get_average_rating(self, obj):
        avg = obj.hotel_reviews.aggregate(Avg('rating'))['rating__avg']
        return round(avg, 1) if avg else 0.0