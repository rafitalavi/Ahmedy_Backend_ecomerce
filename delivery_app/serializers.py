from rest_framework import serializers
from .models import DeliveryTask, DeliveryReceipt
from orders.models import ResturantOrder
from accounts.models import MerchantProfile
from user_address.models import UserAddress
from rest_framework import serializers
from django.utils.timezone import now
from django.db import transaction


class MerchantMiniSerializer(serializers.ModelSerializer):
    phone_number = serializers.CharField(source='user.phone_number', read_only=True)
    email = serializers.EmailField(source='user.email', read_only=True)
    
    # Optional: Create a combined address property if you want a single string
    full_shop_address = serializers.SerializerMethodField()

    class Meta:
        model = MerchantProfile
        fields = [
            'id', 
            'shop_name', 
            'logo', 
            'phone_number', 
            'email',
            'city',
            # Location Data
            'latitude', 
            'longitude',
            # Detailed Address fields from your MerchantProfile model
            'road_street',
            'house_no',
            'floor_no',
            'area_locality',
            'district',
            'postal_code',
            'full_shop_address' # Combined address field
        ]

    def get_full_shop_address(self, obj):
        # Combines the fields into a readable format for the courier
        parts = [obj.house_no, obj.road_street, obj.area_locality, obj.city]
        return ", ".join([p for p in parts if p])
class OrderAddressSerializer(serializers.ModelSerializer):
    # Pulling info from the related User model
    full_name = serializers.CharField(source='user.full_name', read_only=True)
    phone_number = serializers.CharField(source='user.phone_number', read_only=True)

    class Meta:
        model = UserAddress
        fields = [
            'id', 
            'full_name',      # Pulled via source above
            'phone_number',   # Pulled via source above
            'address_label', 
            'full_address',   # Corrected: Match your model field
            'latitude', 
            'longitude',
        ]

class ResturantOrderMiniSerializer(serializers.ModelSerializer):
    merchant = MerchantMiniSerializer(read_only=True)
    delivery_address = OrderAddressSerializer(read_only=True)

    class Meta:
        model = ResturantOrder
        fields = ['order_id', 'total_amount', 'status', 'merchant', 'delivery_address', 'merchant_otp']

from rest_framework import serializers

class DeliveryTaskSerializer(serializers.ModelSerializer):
    delivery_address = OrderAddressSerializer(source='resturant_order.delivery_address', read_only=True)
    merchant = MerchantMiniSerializer(source='resturant_order.merchant', read_only=True)
    
    # Custom field to show the amount with currency
    formatted_earnings = serializers.SerializerMethodField()

    class Meta:
        model = DeliveryTask
        fields = [
            'task_id', 
            'status', 
            'delivery_boy_fee', 
            'formatted_earnings', # 👈 Added this
            'delivery_address', 
            'merchant', 
            'created_at'
        ]

    def get_formatted_earnings(self, obj):
        # Assuming you have currency info in your related models
        # You can hardcode your currency or pull it from the restaurant/order
        return f"৳{obj.delivery_boy_fee}"
class DeliveryReceiptSerializer(serializers.ModelSerializer):
    class Meta:
        model = DeliveryReceipt
        fields = ['receiver_name', 'received_at']
        
        
        
class DeliveryTaskHistorySerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    courier_name = serializers.CharField(source='courier.get_full_name', read_only=True)

    class Meta:
        model = DeliveryTask
        fields = [
            'task_id', 'status', 'status_display', 
            'courier_name', 'delivery_boy_fee', 
            'created_at', 'delivered_at'
        ]
        
        
# class DeliveryTaskDetailSerializer(serializers.ModelSerializer):
#     # Nested information
#     merchant_details = MerchantMiniSerializer(source='resturant_order.merchant', read_only=True)
#     customer_details = OrderAddressSerializer(source='resturant_order.delivery_address', read_only=True)
    
#     # Customer name and order summary
#     customer_name = serializers.CharField(source='resturant_order.customer.full_name', read_only=True)
#     order_items = serializers.SerializerMethodField() # If you have an OrderItems model
#     total_bill = serializers.DecimalField(source='resturant_order.total_amount', max_digits=10, decimal_places=2, read_only=True)
    
#     # Verification codes (Only show if courier is assigned)
#     merchant_otp = serializers.CharField(source='resturant_order.merchant_otp', read_only=True)
#     delivery_otp = serializers.CharField(source='resturant_order.delivery_otp', read_only=True)

#     class Meta:
#         model = DeliveryTask
#         fields = [
#             'task_id', 'status', 'delivery_boy_fee', 'created_at',
#             'merchant_details', 'customer_details', 'customer_name',
#             'order_items', 'total_bill', 'merchant_otp', 'delivery_otp'
#         ]

#     def get_order_items(self, obj):
#         # Assuming you have a related name 'items' on ResturantOrder
#         items = obj.resturant_order.items.all()
#         return [{"name": item.product.name, "quantity": item.quantity} for item in items]


class DeliveryTaskDetailSerializer(serializers.ModelSerializer):
    # Nested information
    merchant_details = MerchantMiniSerializer(source='resturant_order.merchant', read_only=True)
    customer_details = OrderAddressSerializer(source='resturant_order.delivery_address', read_only=True)
    
    # Customer and order metadata
    customer_name = serializers.CharField(source='resturant_order.customer.full_name', read_only=True)
    customer_phone = serializers.CharField(source='resturant_order.customer.phone_number', read_only=True)
    order_items = serializers.SerializerMethodField()
    total_bill = serializers.DecimalField(source='resturant_order.total_amount', max_digits=10, decimal_places=2, read_only=True)
    
    # Verification codes
    merchant_otp = serializers.CharField(source='resturant_order.merchant_otp', read_only=True)
    delivery_otp = serializers.CharField(source='resturant_order.delivery_otp', read_only=True)

    class Meta:
        model = DeliveryTask
        fields = [
            'task_id', 
            'status', 
            'delivery_boy_fee', 
            'created_at',
            'merchant_details', 
            'customer_details', 
            'customer_name',
            'customer_phone',
            'order_items', 
            'total_bill', 
            'merchant_otp', 
            'delivery_otp'
        ]

    def get_order_items(self, obj):
        """
        Fetches items from ResturantOrderItem. 
        Uses 'food' field instead of 'product'.
        """
        order = obj.resturant_order
        items = order.items.all()
        return [
            {
                "name": item.food.name, 
                "quantity": item.quantity,
                "note": item.note  # Added the chef note field from your model
            } 
            for item in items
        ]

    def to_representation(self, instance):
        """
        Security: Hide the delivery_otp until the courier marks the order as PICKED_UP.
        """
        data = super().to_representation(instance)
        
        # Prevent courier from seeing customer OTP while still at the restaurant
        if instance.status != 'PICKED_UP' and instance.status != 'DELIVERED':
            data['delivery_otp'] = "********"
            
        return data
    
class CurrentWorkSerializer(serializers.ModelSerializer):
    # Merchant Details (Pickup)
    merchant_name = serializers.CharField(source='resturant_order.merchant.shop_name', read_only=True)
    merchant_address = serializers.CharField(source='resturant_order.merchant.full_address', read_only=True)
    merchant_lat = serializers.DecimalField(source='resturant_order.merchant.latitude', max_digits=9, decimal_places=6, read_only=True)
    merchant_long = serializers.DecimalField(source='resturant_order.merchant.longitude', max_digits=9, decimal_places=6, read_only=True)

    # Customer Details (Drop-off)
    customer_address = serializers.CharField(source='resturant_order.delivery_address.full_address', read_only=True)
    customer_lat = serializers.DecimalField(source='resturant_order.delivery_address.latitude', max_digits=9, decimal_places=6, read_only=True)
    customer_long = serializers.DecimalField(source='resturant_order.delivery_address.longitude', max_digits=9, decimal_places=6, read_only=True)
    
    order_id = serializers.CharField(source='resturant_order.order_id', read_only=True)

    class Meta:
        model = DeliveryTask
        fields = [
            'task_id', 'order_id', 'status', 'delivery_boy_fee', 
            'merchant_name', 'merchant_address', 'merchant_lat', 'merchant_long',
            'customer_address', 'customer_lat', 'customer_long', 
            'created_at'
        ]


class DeliveryVerifySerializer(serializers.Serializer):
    otp = serializers.CharField(max_length=6, write_only=True)
    receiver_name = serializers.CharField(max_length=100, required=False)
    delivery_photo = serializers.ImageField(required=False)

    def validate_otp(self, value):
        task = self.context.get('task')
        # Check against the OTP stored in the RestaurantOrder
        if value != task.resturant_order.delivery_otp:
            raise serializers.ValidationError("Invalid OTP code. Please verify with the customer.")
        return value

    def save(self):
        task = self.context.get('task')
        order = task.resturant_order
        otp = self.validated_data['otp']
        photo = self.validated_data.get('delivery_photo')
        receiver = self.validated_data.get('receiver_name', order.customer.full_name)

        with transaction.atomic():
            # 1. Update Restaurant Order
            order.status = ResturantOrder.ResturantOrderStatus.DELIVERED
            order.save()

            # 2. Update Delivery Task
            task.status = DeliveryTask.TaskStatus.DELIVERED
            task.delivered_at = now()
            task.save()

            # 3. Create/Update Receipt
            receipt, created = DeliveryReceipt.objects.update_or_create(
                task=task,
                defaults={
                    'is_otp_verified': True,
                    'receiver_name': receiver,
                    'delivery_photo': photo,
                    'receiver_phone': order.customer.phone_number
                }
            )
        return task