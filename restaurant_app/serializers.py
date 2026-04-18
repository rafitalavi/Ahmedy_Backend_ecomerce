from rest_framework import serializers
from .models import FoodCategory, Food, FoodExtraImage, FoodReview
from accounts.models import MerchantProfile , MerchantBanner


class FoodReviewSerializer(serializers.ModelSerializer):
    user_name = serializers.CharField(source='user.full_name', read_only=True)
    user_image = serializers.ImageField(source='user.profile_picture', read_only=True)


    class Meta:
        model = FoodReview
        fields = ['id', 'user_name', 'user_image', 'rating', 'comment', 'created_at']
class CreateReviewSerializer(serializers.ModelSerializer):
    class Meta:
        model = FoodReview
        fields = ['rating', 'comment']     
        
        
class FoodCategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = FoodCategory
        fields = ['id', 'name', 'image','description', 'is_active']

class FoodExtraImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = FoodExtraImage
        fields = ['id', 'image']

class FoodSerializer(serializers.ModelSerializer):
    extra_images = FoodExtraImageSerializer(many=True, read_only=True)
    # This matches the related_name='reviews' in your FoodReview model
    reviews = FoodReviewSerializer(many=True, read_only=True)
    
    # Adding calculated fields for better UI
    average_rating = serializers.SerializerMethodField()
    total_reviews = serializers.SerializerMethodField()
    
    thumbnail = serializers.ImageField(use_url=True)

    class Meta:
        model = Food
        fields = [
            'id', 'name', 'price', 'description', 'thumbnail', 
            'extra_images', 'reviews', 'average_rating', 'total_reviews'
        ]

    def get_average_rating(self, obj):
        from django.db.models import Avg
        avg = obj.reviews.aggregate(Avg('rating'))['rating__avg']
        return round(avg, 1) if avg else 0.0

    def get_total_reviews(self, obj):
        return obj.reviews.count()
        



        
        
          
class MerchantProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = MerchantProfile
        fields = ['id', 'shop_name', 'about', 'logo', 'opening_time', 'closing_time', 'country', 'road_street']
        

class MerchantBannerSerializer(serializers.ModelSerializer):
    class Meta:
        model = MerchantBanner
        fields = ['id', 'banner_file']

class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = FoodCategory
        fields = ['id', 'name', 'image']
class FoodExtraImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = FoodExtraImage
        fields = ['image']

class FoodSerializer(serializers.ModelSerializer):
    # Use the nested serializer for extra images
    extra_images = FoodExtraImageSerializer(many=True, read_only=True)
    
    # Explicitly ensure thumbnail returns the URL
    thumbnail = serializers.ImageField(use_url=True)

    class Meta:
        model = Food
        fields = ['id', 'name', 'price', 'description', 'thumbnail', 'extra_images']
class CategoryWithFoodSerializer(serializers.ModelSerializer):
    foods = FoodSerializer(many=True, read_only=True)
    image = serializers.ImageField(use_url=True) # Ensure this is a URL string

    class Meta:
        model = FoodCategory
        fields = ['id', 'name', 'image', 'description', 'foods']
        
