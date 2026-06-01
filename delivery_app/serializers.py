from rest_framework import serializers
from .models import DeliveryTask, DeliveryReceipt
from orders.models import ResturantOrder, EcommerceOrder
from accounts.models import MerchantProfile
from user_address.models import UserAddress
from rest_framework import serializers
from django.utils.timezone import now
from django.db import transaction
from accounts.models import User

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
    # Using the properties from our refactored model
    pickup_address = serializers.ReadOnlyField() 
    destination_address = serializers.ReadOnlyField()
    order_type = serializers.SerializerMethodField()
    formatted_earnings = serializers.SerializerMethodField()

    class Meta:
        model = DeliveryTask
        fields = [
            'task_id', 
            'order_type',
            'status', 
            'delivery_boy_fee', 
            'formatted_earnings',
            'pickup_address', 
            'destination_address', 
            'created_at'
        ]

    def get_order_type(self, obj):
        # Returns 'resturantorder' or 'ecommerceorder'
        return obj.content_type.model

    def get_formatted_earnings(self, obj):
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
    merchant_details = serializers.SerializerMethodField()
    customer_details = serializers.SerializerMethodField()
    customer_name = serializers.SerializerMethodField()
    customer_phone = serializers.SerializerMethodField()
    order_items = serializers.SerializerMethodField()
    total_bill = serializers.SerializerMethodField()
    merchant_otp = serializers.SerializerMethodField()
    delivery_otp = serializers.SerializerMethodField()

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

    def get_merchant_details(self, obj):
        order = obj.order
        if hasattr(order, 'merchant'):
            return MerchantMiniSerializer(order.merchant).data
        return None

    def get_customer_details(self, obj):
        order = obj.order
        if hasattr(order, 'delivery_address'):
            return OrderAddressSerializer(order.delivery_address).data
        return None

    def get_customer_name(self, obj):
        order = obj.order
        if hasattr(order, 'customer') and hasattr(order.customer, 'full_name'):
            return order.customer.full_name
        return None

    def get_customer_phone(self, obj):
        order = obj.order
        if hasattr(order, 'customer') and hasattr(order.customer, 'phone_number'):
            return order.customer.phone_number
        return None

    def get_order_items(self, obj):
        order = obj.order
        # For ResturantOrder
        if hasattr(order, 'items'):
            items = order.items.all()
            if hasattr(order, 'resturantorderitem_set') or hasattr(order, 'items'):
                return [
                    {"name": getattr(item, 'food', getattr(item, 'product', None)).name if hasattr(item, 'food') or hasattr(item, 'product') else None,
                     "quantity": item.quantity}
                    for item in items
                ]
        return []

    def get_total_bill(self, obj):
        order = obj.order
        if hasattr(order, 'total_amount'):
            return order.total_amount
        return None

    def get_merchant_otp(self, obj):
        order = obj.order
        return getattr(order, 'merchant_otp', None)

    def get_delivery_otp(self, obj):
        order = obj.order
        return getattr(order, 'delivery_otp', None)

    def to_representation(self, instance):
        # Security: Hide the delivery_otp until the courier marks the order as PICKED_UP.
        data = super().to_representation(instance)
        if instance.status != 'PICKED_UP' and instance.status != 'DELIVERED':
            data['delivery_otp'] = "********"
        return data
    
class CurrentWorkSerializer(serializers.ModelSerializer):
    merchant_name = serializers.SerializerMethodField()
    merchant_address = serializers.SerializerMethodField()
    merchant_lat = serializers.SerializerMethodField()
    merchant_long = serializers.SerializerMethodField()

    customer_address = serializers.SerializerMethodField()
    customer_lat = serializers.SerializerMethodField()
    customer_long = serializers.SerializerMethodField()
    order_id = serializers.SerializerMethodField()

    def get_merchant_name(self, obj):
        merchant = getattr(obj.order, 'merchant', None)
        return getattr(merchant, 'shop_name', None)

    def get_merchant_address(self, obj):
        merchant = getattr(obj.order, 'merchant', None)
        if not merchant:
            return None
        parts = [merchant.house_no, merchant.road_street, merchant.area_locality, merchant.city]
        return ", ".join([p for p in parts if p])

    def get_merchant_lat(self, obj):
        merchant = getattr(obj.order, 'merchant', None)
        return getattr(merchant, 'latitude', None)

    def get_merchant_long(self, obj):
        merchant = getattr(obj.order, 'merchant', None)
        return getattr(merchant, 'longitude', None)

    def get_customer_address(self, obj):
        order = obj.order
        if hasattr(order, 'delivery_address') and order.delivery_address:
            return order.delivery_address.full_address
        return getattr(order, 'shipping_address', None)

    def get_customer_lat(self, obj):
        order = obj.order
        if hasattr(order, 'delivery_address') and order.delivery_address:
            return order.delivery_address.latitude
        return None

    def get_customer_long(self, obj):
        order = obj.order
        if hasattr(order, 'delivery_address') and order.delivery_address:
            return order.delivery_address.longitude
        return None

    def get_order_id(self, obj):
        return getattr(obj.order, 'order_id', None)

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
        order = task.order

        if task.status == DeliveryTask.TaskStatus.ACCEPTED:
            otp_value = getattr(order, 'merchant_otp', None)
            err_msg = "Invalid Merchant OTP. Please verify with the merchant."
        elif task.status == DeliveryTask.TaskStatus.PICKED_UP:
            if isinstance(order, ResturantOrder):
                otp_value = order.delivery_otp
            elif isinstance(order, EcommerceOrder):
                otp_value = order.receiver_otp
            else:
                otp_value = None
            err_msg = "Invalid Customer OTP. Please verify with the customer."
        else:
            raise serializers.ValidationError("Task is not in a valid state for OTP verification.")

        if not otp_value or value != otp_value:
            raise serializers.ValidationError(err_msg)
        return value

    def save(self):
        task = self.context.get('task')
        order = task.order
        photo = self.validated_data.get('delivery_photo')
        receiver = self.validated_data.get('receiver_name', None)
        if receiver is None and hasattr(order, 'customer'):
            receiver = order.customer.full_name

        with transaction.atomic():
            if task.status == DeliveryTask.TaskStatus.ACCEPTED:
                # Pickup transition
                if isinstance(order, ResturantOrder):
                    order.status = ResturantOrder.ResturantOrderStatus.ON_THE_WAY
                elif isinstance(order, EcommerceOrder):
                    order.status = EcommerceOrder.OrderStatus.SHIPPED
                order.save()
                
                task.status = DeliveryTask.TaskStatus.PICKED_UP
                task.save()
                
            elif task.status == DeliveryTask.TaskStatus.PICKED_UP:
                # Delivery transition
                if isinstance(order, ResturantOrder):
                    order.status = ResturantOrder.ResturantOrderStatus.DELIVERED
                elif isinstance(order, EcommerceOrder):
                    order.status = EcommerceOrder.OrderStatus.DELIVERED
                order.save()

                task.status = DeliveryTask.TaskStatus.DELIVERED
                task.delivered_at = now()
                task.save()

                # Create/Update Receipt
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


class CourierProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'full_name', 'phone_number', 'email']

class ActiveCourierSerializer(serializers.ModelSerializer):
    courier = CourierProfileSerializer(read_only=True)
    order_id = serializers.IntegerField(source='object_id')
    order_type = serializers.CharField(source='content_type.model')
    destination = serializers.CharField(source='destination_address')

    class Meta:
        model = DeliveryTask
        fields = [
            'task_id', 
            'order_id', 
            'order_type', 
            'status', 
            'courier', 
            'destination', 
            'accepted_at'
        ]