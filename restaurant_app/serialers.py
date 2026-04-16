from rest_framework import serializers
from .models import FoodCategory, Food, FoodExtraImage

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
    
    class Meta:
        model = Food
        fields = ['id', 'category', 'name', 'price', 'description', 'thumbnail', 'is_active', 'extra_images']