from rest_framework import serializers

from delivery_app.models import DeliveryTask
from .models import FoodCategory, Food, FoodExtraImage, FoodReview
from accounts.models import DeliveryProfile, MerchantProfile , MerchantBanner
from orders.models import ResturantOrder, ResturantOrderItem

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
    average_rating = serializers.SerializerMethodField()
    phone = serializers.CharField(source='user.phone_number', read_only=True)
    email = serializers.EmailField(source='user.email', read_only=True)

    class Meta:
        model = MerchantProfile
        fields = [
            'id', 'shop_name', 'about', 'logo', 'opening_time', 'closing_time',
            'country', 'road_street', 'area_locality', 'city', 'district',
            'latitude', 'longitude', 'average_rating', 'phone', 'email',
        ]

    def get_average_rating(self, obj):
        from django.db.models import Avg
        avg = FoodReview.objects.filter(food__merchant=obj).aggregate(avg=Avg('rating'))['avg']
        return round(avg, 1) if avg else 0.0
        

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




class FoodMinimalSerializer(serializers.ModelSerializer):
    class Meta:
        model = Food
        fields = ['id', 'name', 'thumbnail', 'price']

class ResturantOrderItemSerializer(serializers.ModelSerializer):
    food_details = FoodMinimalSerializer(source='food', read_only=True)

    class Meta:
        model = ResturantOrderItem
        fields = ['id', 'food', 'food_details', 'quantity', 'price_at_purchase', 'note']


class CourierSummarySerializer(serializers.ModelSerializer):
    """Simple serializer to show courier details to the merchant."""
    phone_number = serializers.CharField(source='user.phone_number')
    full_name = serializers.CharField(source='user.full_name')
    profile_picture = serializers.ImageField(source='user.profile_picture')

    class Meta:
        model = DeliveryProfile
        fields = ['full_name', 'phone_number', 'profile_picture']

class ResturantOrderSerializer(serializers.ModelSerializer):
    items = ResturantOrderItemSerializer(many=True, read_only=True)
    customer_name = serializers.CharField(source='customer.full_name', read_only=True)
    customer_phone = serializers.CharField(source='customer.phone_number', read_only=True)
    address_details = serializers.CharField(source='delivery_address.complete_address', read_only=True) # Adjust based on your UserAddress model fields
    delivery_boy = serializers.SerializerMethodField()
    class Meta:
        model = ResturantOrder
        fields = [
            'id', 'order_id', 'customer', 'customer_name', 'customer_phone',
            'delivery_address', 'address_details', 'total_amount', 
            'delivery_fee', 'status', 'is_paid', 'items', 'created_at','merchant_otp','delivery_boy'
        
        ]
    def get_delivery_boy(self, obj):
        # Find the task associated with this order
        from django.contrib.contenttypes.models import ContentType
        content_type = ContentType.objects.get_for_model(obj)
        
        task = DeliveryTask.objects.filter(
            content_type=content_type, 
            object_id=obj.id
        ).first()

        if task and task.courier:
            # Return the profile of the courier who accepted the task
            return CourierSummarySerializer(task.courier.delivery_profile).data
        return None