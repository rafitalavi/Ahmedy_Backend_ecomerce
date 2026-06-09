from rest_framework import serializers
from orders.models import (
    EcommerceOrder, EcommerceOrderItem,
    ResturantOrder, ResturantOrderItem,
    HotelBookingOrder, HotelBookingOrderItem,
    BusBookingOrder, BusBookingSeatOrder
)

# --- ECOMMERCE SERIALIZERS ---

class EcommerceOrderItemSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source='product.name', read_only=True)
    image = serializers.ImageField(source='product.thumbnail', read_only=True) # Assuming product has an image

    class Meta:
        model = EcommerceOrderItem
        fields = ['product_name', 'image', 'quantity', 'price_at_purchase']

class EcommerceOrderSerializer(serializers.ModelSerializer):
    items = EcommerceOrderItemSerializer(many=True, read_only=True)
    """Used for the 'Products' tab list view"""
    class Meta:
        model = EcommerceOrder
        fields = ['id', 'order_id', 'total_amount', 'status','is_paid', 'receiver_otp', 'items', 'created_at']

class EcommerceOrderDetailSerializer(serializers.ModelSerializer):
    """Used for the 'Products' detail view"""
    items = EcommerceOrderItemSerializer(many=True, read_only=True)

    class Meta:
        model = EcommerceOrder
        fields = '__all__'


# --- RESTAURANT SERIALIZERS ---

class RestaurantOrderItemSerializer(serializers.ModelSerializer):
    food_name = serializers.CharField(source='food.name', read_only=True)
    image = serializers.ImageField(source='food.image', read_only=True)

    class Meta:
        model = ResturantOrderItem
        fields = ['food_name', 'image', 'quantity', 'price_at_purchase', 'note']

class RestaurantOrderSerializer(serializers.ModelSerializer):
    food_items = RestaurantOrderItemSerializer(many=True, read_only=True)
    """Used for the 'Restaurants' tab list view"""
    merchant_name = serializers.CharField(source='merchant.shop_name', read_only=True)
    
    class Meta:
        model = ResturantOrder
        fields = ['id', 'order_id', 'merchant_name','food_items',  'total_amount', 'status', 'created_at']

class RestaurantOrderDetailSerializer(serializers.ModelSerializer):
    items = RestaurantOrderItemSerializer(many=True, read_only=True)
    merchant_name = serializers.CharField(source='merchant.shop_name', read_only=True)
    merchant_phone = serializers.CharField(source='merchant.phone_number', read_only=True) # Assuming this field exists
    delivery_address_details = serializers.CharField(source='delivery_address.address_line_1', read_only=True)

    class Meta:
        model = ResturantOrder
        fields = [
            'id', 'order_id', 'merchant_name', 'merchant_phone',
            'total_amount', 'delivery_fee', 'status', 'is_paid', 
            'delivery_otp', 'delivery_address_details', 'items', 'created_at'
        ]

# --- HOTEL SERIALIZERS ---

class HotelBookingOrderItemSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source='room_category.name', read_only=True)

    class Meta:
        model = HotelBookingOrderItem
        fields = ['category_name', 'quantity', 'nightly_rate', 'subtotal']

class HotelBookingOrderSerializer(serializers.ModelSerializer):
    """Matches the UI card in image_5e0595.png for Hotels"""
    hotel_name = serializers.CharField(source='merchant.shop_name', read_only=True)
    room_count = serializers.IntegerField(source='number_of_guests', read_only=True) # Or aggregate item quantities
    image = serializers.ImageField(source='merchant.profile_image', read_only=True) 

    class Meta:
        model = HotelBookingOrder
        fields = [
            'id', 'booking_id', 'hotel_name', 'image', 
            'room_count', 'total_amount', 'status', 'check_in_date'
        ]
class HotelBookingOrderDetailSerializer(serializers.ModelSerializer):
    # Nested items to show which rooms were booked
    items = HotelBookingOrderItemSerializer(source='booking_items', many=True, read_only=True)
    hotel_name = serializers.CharField(source='merchant.shop_name', read_only=True)
    hotel_address = serializers.CharField(source='merchant.address', read_only=True) # Assuming address exists
    
    class Meta:
        model = HotelBookingOrder
        fields = [
            'id', 'booking_id', 'hotel_name', 'hotel_address',
            'check_in_date', 'check_out_date', 'number_of_nights',
            'number_of_guests', 'guest_name', 'guest_phone', 
            'guest_email', 'special_requests', 'status', 
            'total_amount', 'is_paid', 'paid_at', 'items', 'created_at'
        ]

# --- BUS SERIALIZERS ---

class BusBookingSeatOrderSerializer(serializers.ModelSerializer):
    seat_number = serializers.CharField(source='seat.seat_number', read_only=True)

    class Meta:
        model = BusBookingSeatOrder
        fields = ['seat_number']

class BusBookingOrderSerializer(serializers.ModelSerializer):
    """Used for the 'Bus services' tab list view"""
    trip_name = serializers.CharField(source='trip.trip_name', read_only=True)

    class Meta:
        model = BusBookingOrder
        fields = [
            'id', 'booking_id', 'trip_name', 'passenger_name', 
            'seat_count', 'total_amount', 'status', 'created_at'
        ]
        
class BusBookingOrderDetailSerializer(serializers.ModelSerializer):
    # Nested information for the UI
    trip_name = serializers.CharField(source='trip.trip_name', read_only=True)
    bus_number = serializers.CharField(source='trip.bus.bus_number', read_only=True) # Assuming relation exists
    pickup = serializers.CharField(source='pickup_point.point_name', read_only=True)
    dropoff = serializers.CharField(source='dropoff_point.point_name', read_only=True)
    
    # List of seats booked
    seats = BusBookingSeatOrderSerializer(source='booking_seats', many=True, read_only=True)
    
    class Meta:
        model = BusBookingOrder
        fields = [
            'id', 'booking_id', 'trip_name', 'bus_number',
            'passenger_name', 'passenger_phone', 'seat_count',
            'pickup', 'dropoff', 'total_amount', 'status', 
            'is_paid', 'seats', 'created_at'
        ]

class CustomerRecentActivitySerializer(serializers.Serializer):
    id = serializers.CharField()
    order_id = serializers.SerializerMethodField()
    service_type = serializers.SerializerMethodField()
    title = serializers.SerializerMethodField()
    image = serializers.SerializerMethodField()
    total_amount = serializers.DecimalField(max_digits=12, decimal_places=2)
    status = serializers.CharField()
    is_paid = serializers.BooleanField()
    created_at = serializers.DateTimeField()

    def get_order_id(self, obj):
        if hasattr(obj, 'order_id'):
            return obj.order_id
        elif hasattr(obj, 'booking_id'):
            return obj.booking_id
        return str(obj.id)

    def get_service_type(self, obj):
        if isinstance(obj, EcommerceOrder):
            return "ECOMMERCE"
        elif isinstance(obj, ResturantOrder):
            return "RESTAURANT"
        elif isinstance(obj, BusBookingOrder):
            return "BUS"
        elif isinstance(obj, HotelBookingOrder):
            return "HOTEL"
        return "UNKNOWN"

    def get_title(self, obj):
        if isinstance(obj, EcommerceOrder):
            return obj.merchant.shop_name if obj.merchant else "E-Commerce Order"
        elif isinstance(obj, ResturantOrder):
            return obj.merchant.shop_name if obj.merchant else "Restaurant Order"
        elif isinstance(obj, BusBookingOrder):
            return obj.trip.trip_name if obj.trip else "Bus Booking"
        elif isinstance(obj, HotelBookingOrder):
            return obj.merchant.shop_name if obj.merchant else "Hotel Booking"
        return ""

    def get_image(self, obj):
        request = self.context.get('request')
        logo = None
        if isinstance(obj, (EcommerceOrder, ResturantOrder, HotelBookingOrder)):
            logo = obj.merchant.logo if obj.merchant else None
        elif isinstance(obj, BusBookingOrder):
            logo = obj.trip.bus.image if (obj.trip and obj.trip.bus) else None
            if not logo and obj.trip and obj.trip.merchant:
                logo = obj.trip.merchant.logo

        if logo:
            try:
                return request.build_absolute_uri(logo.url) if request else logo.url
            except Exception:
                return str(logo)
        return None