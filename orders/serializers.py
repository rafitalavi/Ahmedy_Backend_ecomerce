from rest_framework import serializers
from .models import (
    EcommerceOrder, EcommerceOrderItem, 
    EcommerceFinancialTransaction, MpesaPayment
)

class EcommerceOrderItemSerializer(serializers.ModelSerializer):
    """Serializes individual items within an order, including variant details."""
    product_name = serializers.ReadOnlyField(source='product.name')
    variant_name = serializers.ReadOnlyField(source='variant.name')
    color_name = serializers.ReadOnlyField(source='color.name')

    class Meta:
        model = EcommerceOrderItem
        fields = [
            'product', 'product_name', 'variant', 'variant_name', 
            'color', 'color_name', 'quantity', 'price_at_purchase', 
            'customer_note'
        ]

class EcommerceFinancialTransactionSerializer(serializers.ModelSerializer):
    """Provides a breakdown of the financial splits for the platform and merchant."""
    class Meta:
        model = EcommerceFinancialTransaction
        fields = [
            'site_commission_from_merchant', 'site_delivery_commission',
            'total_delivery_charge', 'delivery_boy_net_earnings', 
            'merchant_net_payout'
        ]

class EcommerceOrderSerializer(serializers.ModelSerializer):
    """The main order serializer including items, financials, and currency info."""
    items = EcommerceOrderItemSerializer(many=True, read_only=True)
    ledger = EcommerceFinancialTransactionSerializer(read_only=True)
    merchant_name = serializers.ReadOnlyField(source='merchant.shop_name')
    
    # Dynamic Currency Fields based on CountryCurrency model
    currency_code = serializers.SerializerMethodField()
    currency_symbol = serializers.SerializerMethodField()

    class Meta:
        model = EcommerceOrder
        fields = [
            'order_id', 'customer', 'merchant', 'merchant_name',
            'subtotal', 'delivery_fee', 'total_amount', 'shipping_address',
            'status', 'is_paid', 'receiver_otp', 'merchant_otp',
            'items', 'ledger', 'currency_code', 'currency_symbol',
            'created_at'
        ]
        read_only_fields = ['order_id', 'receiver_otp', 'merchant_otp']

    def get_currency_code(self, obj):
        return obj.customer.country.currency_code if obj.customer.country else "USD"

    def get_currency_symbol(self, obj):
        # Assumes currency_name or a symbol field exists in CountryCurrency
        return obj.customer.country.currency_name if obj.customer.country else "$"