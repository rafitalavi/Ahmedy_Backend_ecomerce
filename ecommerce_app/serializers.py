from django.db.models import Avg
from rest_framework import serializers
from .models import Product, Category, Color, ProductVariant, ProductAttribute, AttributeValue, ProductImage , product_review


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ['id', 'name']
        
class ColorSerializer(serializers.ModelSerializer): # Fixed Naming
    class Meta:
        model = Color
        fields = ['id', 'name', 'hex_code']

class AttributeValueSerializer(serializers.ModelSerializer):
    class Meta:
        model = AttributeValue
        fields = ['id', 'value']

class ProductAttributeSerializer(serializers.ModelSerializer):
    # Removed read_only=True so you can POST data to these
    values = AttributeValueSerializer(many=True)

    class Meta:
        model = ProductAttribute
        fields = ['id', 'name', 'values']

class ProductCreateSerializer(serializers.ModelSerializer):
    # Removed read_only=True to allow creation via this serializer
    attributes = ProductAttributeSerializer(many=True, required=False)
    colors = ColorSerializer(many=True, required=False)

    class Meta:
        model = Product
        fields = [
            'id', 'name', 'base_price', 'category', 'description', 
            'thumbnail', 'is_discountable', 'discount_percent', 
            'start_date', 'end_date', 'has_variants', 'has_colors',
            'total_stock', 'attributes', 'colors'
        ]

    # Note: To make nested creation work automatically, 
    # you would need to override the .create() method here.
class ProductDataSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source='category.name', read_only=True)
    # Get the "Pool" of colors and attributes created in Step 1
    colors = serializers.SerializerMethodField()
    attributes = serializers.SerializerMethodField()

    class Meta:
        model = Product
        fields = [
            'id', 'name', 'base_price', 'category', 'category_name', 
            'description', 'thumbnail', 'has_variants', 'has_colors',
            'is_discountable', 'discount_percent', 'colors', 'attributes'
        ]

    def get_colors(self, obj):
        # This returns the colors you just saved in Step 1
        return Color.objects.all().values('id', 'name', 'hex_code')

    def get_attributes(self, obj):
        # This returns the "Criteria" (Size, etc.) specific to this product
        attrs = ProductAttribute.objects.filter(product=obj)
        return [
            {
                "id": a.id,
                "name": a.name,
                "values": list(a.values.values('id', 'value'))
            } for a in attrs
        ]
class ColorSerializer(serializers.ModelSerializer):
    class Meta:
        model = Color
        fields = ['id', 'name', 'hex_code']

class AttributeValueSerializer(serializers.ModelSerializer):
    class Meta:
        model = AttributeValue
        fields = ['id', 'value']
class ProductVariantImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductImage
        fields = ['id', 'product', 'variant', 'image']
class ProductVariantSerializer(serializers.ModelSerializer):
    color = ColorSerializer(read_only=True)
    other_attributes = AttributeValueSerializer(many=True, read_only=True)
    variant_images = ProductVariantImageSerializer(many=True, read_only=True)
    
    class Meta:
        model = ProductVariant
        fields = ['id', 'color', 'other_attributes', 'stock' ,'variant_images']

class ProductDetailSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source='category.name', read_only=True)
    variants = ProductVariantSerializer(many=True, read_only=True)
    attributes = serializers.SerializerMethodField()
    average_rating = serializers.SerializerMethodField()

    class Meta:
        model = Product
        fields = [
            'id', 'name', 'category_name', 'base_price', 'description', 'is_active',
            'thumbnail', 'is_discountable', 'discount_percent', 
            'has_variants', 'variants', 'attributes', 'total_stock', 'average_rating'
        ]

    def get_attributes(self, obj):
        # We fetch the ProductAttribute objects
        attrs = ProductAttribute.objects.filter(product=obj)
        return [
            {
                "id": a.id, 
                "name": a.name, 
                "values": [
                    {"id": v.id, "value": v.value} for v in a.values.all()
                ]
            } for a in attrs
        ]

    def get_average_rating(self, obj):
        avg_rating = obj.reviews.aggregate(avg=Avg('rating'))['avg']
        if avg_rating is None:
            return None
        return round(avg_rating, 2)
        
        
class ProductReviewSerializer(serializers.ModelSerializer):
    user_name = serializers.CharField(source='user.full_name', read_only=True)
    user_image = serializers.SerializerMethodField()

    class Meta:
        model = product_review
        fields = ['id', 'user_name', 'user_image', 'rating', 'comment', 'created_at']

    def get_user_image(self, obj):
        if obj.user.profile_picture:
            request = self.context.get('request')
            if request:
                return request.build_absolute_uri(obj.user.profile_picture.url)
            return obj.user.profile_picture.url
        return None