from rest_framework import serializers
from .models import (
    EcommerceOrder, EcommerceOrderItem, 
    EcommerceFinancialTransaction, MpesaPayment, BusBookingOrder, BusBookingSeatOrder
)
from user_address.models import UserAddress
from restaurant_app.models import Food
from bus_service_app.models import Trip, Seat, TripPoint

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
    
    
class FoodCheckoutSerializer(serializers.Serializer):
    food_id = serializers.UUIDField()
    address_id = serializers.UUIDField()
    quantity = serializers.IntegerField(min_value=1, default=1)
    phone_number = serializers.CharField(max_length=15)
    note = serializers.CharField(required=False, allow_blank=True, max_length=255)

    def validate_food_id(self, value):
        if not Food.objects.filter(id=value, is_active=True).exists():
            raise serializers.ValidationError("Food item not found or inactive.")
        return value

    def validate_address_id(self, value):
        user = self.context['request'].user
        if not UserAddress.objects.filter(id=value, user=user).exists():
            raise serializers.ValidationError("Address does not belong to your account.")
        return value


class BusBookingCreateSerializer(serializers.Serializer):
    trip_id = serializers.IntegerField()
    seat_ids = serializers.ListField(child=serializers.IntegerField(), allow_empty=False)
    pickup_point_id = serializers.IntegerField(required=False)
    dropoff_point_id = serializers.IntegerField(required=False)
    passenger_name = serializers.CharField(max_length=255)
    passenger_phone = serializers.CharField(max_length=15)

    def validate(self, attrs):
        try:
            trip = Trip.objects.get(id=attrs['trip_id'], is_active=True, status='SCHEDULED')
        except Trip.DoesNotExist:
            raise serializers.ValidationError({'trip_id': 'Trip not found or not available for booking.'})

        seat_ids = attrs.get('seat_ids', [])
        unique_seat_ids = list(dict.fromkeys(seat_ids))
        if len(unique_seat_ids) != len(seat_ids):
            raise serializers.ValidationError({'seat_ids': 'Duplicate seat ids are not allowed.'})

        seats = Seat.objects.filter(id__in=unique_seat_ids, bus=trip.bus, is_active=True)
        if seats.count() != len(unique_seat_ids):
            raise serializers.ValidationError({'seat_ids': 'One or more seats are invalid for this trip.'})

        booked_seat_ids = BusBookingSeatOrder.objects.filter(
            seat_id__in=unique_seat_ids,
            booking__trip=trip,
            booking__status__in=[BusBookingOrder.BookingStatus.PENDING, BusBookingOrder.BookingStatus.CONFIRMED],
        ).values_list('seat_id', flat=True)

        if booked_seat_ids:
            raise serializers.ValidationError({'seat_ids': f'Seats already booked: {list(booked_seat_ids)}'})

        pickup_point_id = attrs.get('pickup_point_id')
        if pickup_point_id and not TripPoint.objects.filter(id=pickup_point_id, trip=trip, point_type='PICKUP').exists():
            raise serializers.ValidationError({'pickup_point_id': 'Invalid pickup point for this trip.'})

        dropoff_point_id = attrs.get('dropoff_point_id')
        if dropoff_point_id and not TripPoint.objects.filter(id=dropoff_point_id, trip=trip, point_type='DROPOFF').exists():
            raise serializers.ValidationError({'dropoff_point_id': 'Invalid dropoff point for this trip.'})

        attrs['trip'] = trip
        attrs['seats'] = list(seats)
        return attrs

    def create(self, validated_data):
        request = self.context['request']
        trip = validated_data['trip']
        seats = validated_data['seats']

        pickup_point = None
        if validated_data.get('pickup_point_id'):
            pickup_point = TripPoint.objects.get(id=validated_data['pickup_point_id'])

        dropoff_point = None
        if validated_data.get('dropoff_point_id'):
            dropoff_point = TripPoint.objects.get(id=validated_data['dropoff_point_id'])

        amount_per_seat = trip.price_per_seat or 0
        seat_count = len(seats)
        total_amount = amount_per_seat * seat_count

        booking = BusBookingOrder.objects.create(
            trip=trip,
            customer=request.user,
            pickup_point=pickup_point,
            dropoff_point=dropoff_point,
            passenger_name=validated_data['passenger_name'],
            passenger_phone=validated_data['passenger_phone'],
            seat_count=seat_count,
            amount_per_seat=amount_per_seat,
            total_amount=total_amount,
        )

        BusBookingSeatOrder.objects.bulk_create(
            [BusBookingSeatOrder(booking=booking, seat=seat) for seat in seats]
        )

        return booking


class BusBookingOrderSerializer(serializers.ModelSerializer):
    trip_name = serializers.ReadOnlyField(source='trip.trip_name')
    trip_date = serializers.ReadOnlyField(source='trip.trip_date')
    seat_numbers = serializers.SerializerMethodField()
    pickup_point_name = serializers.ReadOnlyField(source='pickup_point.name')
    dropoff_point_name = serializers.ReadOnlyField(source='dropoff_point.name')

    class Meta:
        model = BusBookingOrder
        fields = [
            'id', 'booking_id', 'trip', 'trip_name', 'trip_date',
            'passenger_name', 'passenger_phone',
            'pickup_point', 'pickup_point_name',
            'dropoff_point', 'dropoff_point_name',
            'seat_count', 'seat_numbers',
            'amount_per_seat', 'total_amount',
            'status', 'is_paid', 'created_at',
        ]

    def get_seat_numbers(self, obj):
        return [item.seat.seat_number for item in obj.booking_seats.select_related('seat').all()]


class CancelOrderRefundSerializer(serializers.Serializer):
    order_type = serializers.ChoiceField(choices=['ECOMMERCE', 'RESTAURANT', 'BUS', 'HOTEL'])
    order_id = serializers.CharField(max_length=50)
    reason = serializers.CharField(required=False, allow_blank=True)
    
    
    
class MerchantOrderItemSerializer(serializers.ModelSerializer):
    product_name = serializers.ReadOnlyField(source='product.name')
    
    class Meta:
        model = EcommerceOrderItem
        fields = ['id', 'product_name', 'quantity', 'price_at_purchase', 'customer_note']

class MerchantOrderSerializer(serializers.ModelSerializer):
    customer_name = serializers.ReadOnlyField(source='customer.full_name')
    customer_email = serializers.ReadOnlyField(source='customer.email')
    items_count = serializers.SerializerMethodField()

    class Meta:
        model = EcommerceOrder
        fields = [
            'id', 'order_id', 'customer_name', 'customer_email', 
            'total_amount', 'status', 'is_paid', 'created_at', 'items_count'
        ]

    def get_items_count(self, obj):
        return obj.items.count()

class MerchantOrderDetailSerializer(serializers.ModelSerializer):
    items = MerchantOrderItemSerializer(many=True, read_only=True)
    customer_name = serializers.ReadOnlyField(source='customer.full_name')
    customer_phone = serializers.ReadOnlyField(source='customer.phone_number')

    class Meta:
        model = EcommerceOrder
        fields = [
            'id', 'order_id', 'customer_name', 'customer_phone',
            'subtotal', 'delivery_fee', 'total_amount', 'shipping_address',
            'status', 'is_paid', 'receiver_otp', 'merchant_otp', 
            'created_at', 'items'
        ]