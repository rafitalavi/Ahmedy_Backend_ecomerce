# orders/serializers.py
from decimal import Decimal

from checkout.models import CartItem
from rest_framework import serializers

# orders/serializers.py
from decimal import Decimal


from rest_framework import serializers
from decimal import Decimal
from django.utils import timezone

class CartItemSerializer(serializers.ModelSerializer):
    product_name = serializers.ReadOnlyField(source='product.name')
    thumbnail = serializers.ImageField(source='product.thumbnail', read_only=True)
    unit_price = serializers.ReadOnlyField(source='product.base_price')
    merchant_id = serializers.ReadOnlyField(source='product.merchant.id')
    # Calculated fields
    current_unit_price = serializers.SerializerMethodField()
    item_total = serializers.SerializerMethodField()
    variant_details = serializers.SerializerMethodField()

    class Meta:
        model = CartItem
        fields = [
            'id', 'product', 'product_name', 'merchant_id', 'thumbnail', 'variant', 'color', 
            'quantity', 'instruction', 'unit_price', 'current_unit_price', 
            'item_total', 'variant_details'
        ]

    def get_current_unit_price(self, obj):
        """Calculates discount logic directly here instead of the model"""
        product = obj.product
        base_price = product.base_price
        now = timezone.now().date()

        if product.is_discountable and product.discount_percent > 0:
            # Check date validity
            start_ok = product.start_date <= now if product.start_date else True
            end_ok = product.end_date >= now if product.end_date else True
            
            if start_ok and end_ok:
                reduction = (base_price * Decimal(product.discount_percent)) / Decimal(100)
                return (base_price - reduction).quantize(Decimal('0.01'))
        
        return base_price

    def get_item_total(self, obj):
        # Reuse the logic from above for the total
        price = self.get_current_unit_price(obj)
        return price * obj.quantity

    def get_variant_details(self, obj):
        details = []
        if obj.variant:
            # Optimization: This assumes you used prefetch_related in the view
            attrs = [f"{v.attribute.name}: {v.value}" for v in obj.variant.other_attributes.all()]
            details.extend(attrs)
        if obj.color:
            details.append(f"Color: {obj.color.name}")
        return ", ".join(details) if details else "Standard"