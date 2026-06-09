from rest_framework import serializers
from .models import (
    EcommerceOrder, EcommerceOrderItem, 
    EcommerceFinancialTransaction, MpesaPayment, BusBookingOrder, BusBookingSeatOrder,
    HotelBookingOrder, HotelBookingOrderItem, HotelBookingMpesaPayment, HotelFinancialTransaction
)
from user_address.models import UserAddress
from restaurant_app.models import Food
from bus_service_app.models import Trip, Seat, TripPoint
from accounts.models import DeliveryProfile
from django.contrib.contenttypes.models import ContentType
from delivery_app.models import DeliveryTask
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

    def validate_passenger_phone(self, value):
        from .services import MpesaService
        try:
            MpesaService.normalize_phone(value)
        except ValueError as e:
            raise serializers.ValidationError(str(e))
        return value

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
    product_thumbnail = serializers.SerializerMethodField()
    product_images = serializers.SerializerMethodField()
    variant_image = serializers.SerializerMethodField()
    
    class Meta:
        model = EcommerceOrderItem
        fields = ['id', 'product_name', 'quantity', 'price_at_purchase', 'customer_note', 'product_thumbnail', 'product_images', 'variant_image']

    def get_product_thumbnail(self, obj):
        request = self.context.get('request')
        thumb = getattr(obj.product, 'thumbnail', None)
        if not thumb:
            return None
        try:
            return request.build_absolute_uri(thumb.url) if request else thumb.url
        except Exception:
            return str(thumb)

    def get_product_images(self, obj):
        request = self.context.get('request')
        images = []
        for img in getattr(obj.product, 'images').all():
            try:
                images.append(request.build_absolute_uri(img.image.url) if request else img.image.url)
            except Exception:
                images.append(str(img.image))
        return images

    def get_variant_image(self, obj):
        request = self.context.get('request')
        # Prefer variant-specific image
        if obj.variant:
            v_images = obj.variant.variant_images.all()
            if v_images.exists():
                try:
                    return request.build_absolute_uri(v_images.first().image.url) if request else v_images.first().image.url
                except Exception:
                    return str(v_images.first().image)
        # Fallback to product thumbnail
        thumb = getattr(obj.product, 'thumbnail', None)
        if not thumb:
            return None
        try:
            return request.build_absolute_uri(thumb.url) if request else thumb.url
        except Exception:
            return str(thumb)

class MerchantOrderSerializer(serializers.ModelSerializer):
    customer_name = serializers.ReadOnlyField(source='customer.full_name')
    customer_email = serializers.ReadOnlyField(source='customer.email')
    items_count = serializers.SerializerMethodField()
    items = MerchantOrderItemSerializer(many=True, read_only=True)

    class Meta:
        model = EcommerceOrder
        fields = [
            'id', 'order_id', 'customer_name', 'customer_email', 
            'total_amount', 'status', 'is_paid', 'created_at', 'items_count', 'items'
        ]

    def get_items_count(self, obj):
        return obj.items.count()
class CourierPublicProfileSerializer(serializers.ModelSerializer):
    """
    Shows limited courier info to the merchant (e.g., Name, Photo, Phone).
    """
    full_name = serializers.CharField(source='user.full_name')
    phone_number = serializers.CharField(source='user.phone_number')
    profile_picture = serializers.ImageField(source='user.profile_picture')

    class Meta:
        model = DeliveryProfile
        fields = ['full_name', 'phone_number', 'profile_picture']

class MerchantOrderDetailSerializer(serializers.ModelSerializer):
    items = MerchantOrderItemSerializer(many=True, read_only=True)
    customer_name = serializers.ReadOnlyField(source='customer.full_name')
    customer_phone = serializers.ReadOnlyField(source='customer.phone_number')
    delivery_details = serializers.SerializerMethodField()

    class Meta:
        model = EcommerceOrder
        fields = [
            'id', 'order_id', 'customer_name', 'customer_phone',
            'subtotal', 'delivery_fee', 'total_amount', 'shipping_address',
            'status', 'is_paid', 'receiver_otp', 'merchant_otp', 
            'created_at', 'items','delivery_details'
        ]
    def get_delivery_details(self, obj):
        # 1. Identify the content type for this specific order model
        content_type = ContentType.objects.get_for_model(obj)
        
        # 2. Find the delivery task linked to this order
        task = DeliveryTask.objects.filter(
            content_type=content_type, 
            object_id=obj.id
        ).first()

        if not task or not task.courier:
            return None

        # 3. Return the courier's profile and the current delivery status
        return {
            "task_id": task.task_id,
            "status": task.status,
            "courier": CourierPublicProfileSerializer(task.courier.delivery_profile).data if hasattr(task.courier, 'delivery_profile') else None
        }


# ==================== Hotel Booking Serializers ====================

class HotelBookingOrderItemSerializer(serializers.ModelSerializer):
    """Serializes individual room bookings within a hotel order."""
    room_category_name = serializers.ReadOnlyField(source='room_category.name')
    assigned_room_number = serializers.ReadOnlyField(source='assigned_room.room_number_or_name')

    class Meta:
        model = HotelBookingOrderItem
        fields = [
            'id', 'room_category', 'room_category_name', 'assigned_room',
            'assigned_room_number', 'quantity', 'nightly_rate',
            'number_of_nights', 'subtotal', 'created_at'
        ]
        read_only_fields = ['id', 'assigned_room', 'created_at']


class HotelFinancialTransactionSerializer(serializers.ModelSerializer):
    """Breakdown of commission and payouts for hotel booking."""
    class Meta:
        model = HotelFinancialTransaction
        fields = [
            'total_booking_amount', 'site_commission_from_merchant',
            'commission_percentage', 'merchant_net_payout'
        ]
        read_only_fields = fields


class HotelBookingOrderSerializer(serializers.ModelSerializer):
    """Main hotel booking order serializer."""
    booking_items = HotelBookingOrderItemSerializer(many=True, read_only=True)
    ledger = HotelFinancialTransactionSerializer(read_only=True)
    merchant_name = serializers.ReadOnlyField(source='merchant.shop_name')
    customer_name = serializers.ReadOnlyField(source='customer.full_name')
    merchant_logo = serializers.SerializerMethodField()

    class Meta:
        model = HotelBookingOrder
        fields = [
            'id', 'booking_id', 'customer', 'customer_name', 'merchant',
            'merchant_name', 'merchant_logo', 'check_in_date', 'check_out_date',
            'number_of_nights', 'number_of_guests', 'guest_name', 'guest_phone',
            'guest_email', 'special_requests', 'subtotal', 'total_amount',
            'booking_items', 'ledger', 'status', 'is_paid', 'paid_at',
            'created_at', 'updated_at'
        ]
        read_only_fields = [
            'id', 'booking_id', 'customer', 'subtotal', 'total_amount',
            'paid_at', 'created_at', 'updated_at'
        ]

    def get_merchant_logo(self, obj):
        request = self.context.get('request')
        logo = getattr(obj.merchant, 'logo', None)
        if not logo:
            return None
        try:
            return request.build_absolute_uri(logo.url) if request else logo.url
        except Exception:
            return str(logo)


class HotelBookingCreateSerializer(serializers.Serializer):
    """Serializer for creating new hotel bookings with multiple room categories."""
    merchant_id = serializers.UUIDField()
    check_in_date = serializers.DateField(format='%Y-%m-%d')
    check_out_date = serializers.DateField(format='%Y-%m-%d')
    
    guest_name = serializers.CharField(max_length=255)
    guest_phone = serializers.CharField(max_length=15)
    guest_email = serializers.EmailField(required=False, allow_blank=True)
    number_of_guests = serializers.IntegerField(min_value=1, default=1)
    special_requests = serializers.CharField(required=False, allow_blank=True)
    
    # Room bookings: list of {category_id, quantity}
    room_bookings = serializers.ListField(
        child=serializers.DictField(
            child=serializers.CharField(),
        ),
        allow_empty=False
    )

    def validate_check_in_date(self, value):
        from datetime import datetime
        today = datetime.now().date()
        if value < today:
            raise serializers.ValidationError("Check-in date cannot be in the past.")
        return value

    def validate(self, attrs):
        check_in = attrs.get('check_in_date')
        check_out = attrs.get('check_out_date')
        
        if check_out <= check_in:
            raise serializers.ValidationError(
                "Check-out date must be after check-in date."
            )
        
        # Validate room bookings format
        room_bookings = attrs.get('room_bookings', [])
        if not room_bookings:
            raise serializers.ValidationError(
                {'room_bookings': 'At least one room must be booked.'}
            )
        
        for booking in room_bookings:
            if 'category_id' not in booking:
                raise serializers.ValidationError(
                    {'room_bookings': 'Each booking must have a category_id.'}
                )
            if 'quantity' not in booking:
                raise serializers.ValidationError(
                    {'room_bookings': 'Each booking must have a quantity.'}
                )
            try:
                quantity = int(booking['quantity'])
                if quantity < 1:
                    raise ValueError
            except (ValueError, TypeError):
                raise serializers.ValidationError(
                    {'room_bookings': 'Quantity must be a positive integer.'}
                )
        
        return attrs


class HotelBookingListSerializer(serializers.ModelSerializer):
    """Simplified serializer for listing hotel bookings."""
    merchant_name = serializers.ReadOnlyField(source='merchant.shop_name')
    customer_name = serializers.ReadOnlyField(source='customer.full_name')

    class Meta:
        model = HotelBookingOrder
        fields = [
            'id', 'booking_id', 'customer_name', 'merchant_name',
            'check_in_date', 'check_out_date', 'total_amount',
            'status', 'is_paid', 'created_at'
        ]


class HotelBookingMpesaPaymentSerializer(serializers.ModelSerializer):
    """Serializer for M-Pesa payment records."""
    booking_id = serializers.ReadOnlyField(source='booking.booking_id')

    class Meta:
        model = HotelBookingMpesaPayment
        fields = [
            'id', 'booking', 'booking_id', 'amount', 'phone_number',
            'mpesa_receipt_number', 'is_successful', 'created_at'
        ]
        read_only_fields = [
            'id', 'mpesa_receipt_number', 'is_successful', 'created_at'
        ]


class HotelBookingAvailabilitySerializer(serializers.Serializer):
    """Serializer for checking room availability and pricing."""
    merchant_id = serializers.UUIDField()
    check_in_date = serializers.DateField(format='%Y-%m-%d')
    check_out_date = serializers.DateField(format='%Y-%m-%d')
    
    def validate(self, attrs):
        check_in = attrs.get('check_in_date')
        check_out = attrs.get('check_out_date')
        
        if check_out <= check_in:
            raise serializers.ValidationError(
                "Check-out date must be after check-in date."
            )
        return attrs