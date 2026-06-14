from django.db import models

# Create your models here.
import uuid, string, secrets
from django.db import models
from django.utils.timezone import now
from user_address.models import UserAddress
from restaurant_app.models import Food
class EcommerceOrder(models.Model):
    class OrderStatus(models.TextChoices):
        PENDING = 'PENDING', 'Pending'
        CONFIRMED = 'CONFIRMED', 'Confirmed'
        PROCESSING = 'PROCESSING', 'Processing'
        READY = 'READY', 'Ready'
        ASSIGNED = 'ASSIGNED', 'Assigned to Delivery'
        SHIPPED = 'SHIPPED', 'Shipped'
        DELIVERED = 'DELIVERED', 'Delivered'
        CANCELLED = 'CANCELLED', 'Cancelled'

    order_id = models.CharField(max_length=20, unique=True, editable=False)
    customer = models.ForeignKey('accounts.User', on_delete=models.CASCADE, related_name='orders')
    merchant = models.ForeignKey('accounts.MerchantProfile', on_delete=models.CASCADE, related_name='orders')
    delivery_address = models.ForeignKey(UserAddress, on_delete=models.SET_NULL, null=True, blank=True)
    
    # Financial snapshots
    subtotal = models.DecimalField(max_digits=12, decimal_places=2)
    delivery_fee = models.DecimalField(max_digits=10, decimal_places=2)
    total_amount = models.DecimalField(max_digits=12, decimal_places=2)
    shipping_address = models.TextField(blank=True)
    
    # Security OTPs (Two-factor verification)
    receiver_otp = models.CharField(max_length=6, blank=True, help_text="OTP for the customer to provide")
    merchant_otp = models.CharField(max_length=6, blank=True, help_text="OTP for the merchant/driver to verify")
    
    status = models.CharField(max_length=20, choices=OrderStatus.choices, default=OrderStatus.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)
    is_paid = models.BooleanField(default=False)

    def save(self, *args, **kwargs):
        if not self.order_id:
            # Generate Standardized ID: ORD-20260429-X8Y9
            self.order_id = f"ORD-{now().strftime('%Y%m%d')}-{secrets.token_hex(3).upper()}"
        if not self.receiver_otp:
            self.receiver_otp = str(secrets.randbelow(899999) + 100000)
        if not self.merchant_otp:
            self.merchant_otp = str(secrets.randbelow(899999) + 100000)
        super().save(*args, **kwargs)

class EcommerceOrderItem(models.Model):
    order = models.ForeignKey(EcommerceOrder, related_name='items', on_delete=models.CASCADE)
    product = models.ForeignKey('ecommerce_app.Product', on_delete=models.SET_NULL, null=True)
    
    # Track specific variant choices
    variant = models.ForeignKey('ecommerce_app.ProductVariant', on_delete=models.SET_NULL, null=True, blank=True)
    color = models.ForeignKey('ecommerce_app.Color', on_delete=models.SET_NULL, null=True, blank=True)
    
    quantity = models.PositiveIntegerField(default=1)
    price_at_purchase = models.DecimalField(max_digits=10, decimal_places=2)
    
    # Per-product note (e.g., "Gift wrap this item")
    customer_note = models.TextField(null=True, blank=True)

    def __str__(self):
        variant_info = f" ({self.variant})" if self.variant else ""
        return f"{self.product.name}{variant_info} x {self.quantity}"


class ResturantOrder(models.Model):
    class ResturantOrderStatus(models.TextChoices):
        PENDING = 'PENDING', 'Pending'
        CONFIRMED = 'CONFIRMED', 'Confirmed'
        PREPARING = 'PREPARING', 'Preparing'
        READY = 'READY', 'Ready',
        ASSIGNED = 'ASSIGNED', 'Assigned to Delivery'
        ON_THE_WAY = 'ON_THE_WAY', 'On the Way'
        DELIVERED = 'DELIVERED', 'Delivered'
        CANCELLED = 'CANCELLED', 'Cancelled'

    order_id = models.CharField(max_length=20, unique=True, editable=False)
    customer = models.ForeignKey('accounts.User', on_delete=models.CASCADE, related_name='resturant_orders')
    merchant = models.ForeignKey('accounts.MerchantProfile', on_delete=models.CASCADE, related_name='resturant_orders')
    
    # Linked to your existing UserAddress table
    delivery_address = models.ForeignKey(UserAddress, on_delete=models.SET_NULL, null=True)
    
    # Financials
    total_amount = models.DecimalField(max_digits=10, decimal_places=2)
    delivery_fee = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    merchant_otp = models.CharField(max_length=6, blank=True, help_text="OTP for the merchant/driver to verify")
    
    status = models.CharField(max_length=20, choices=ResturantOrderStatus.choices, default=ResturantOrderStatus.PENDING)
    delivery_otp = models.CharField(max_length=6, blank=True)
    is_paid = models.BooleanField(default=False)
    
    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        # .pk is None only when the object is created for the first time
        if not self.pk:
            # 1. Generate Order ID
            if not self.order_id:
                self.order_id = f"RST-{now().strftime('%Y%m%d')}-{secrets.token_hex(2).upper()}"
            
            # 2. Generate OTPs (Only if not already set manually)
            if not self.delivery_otp:
                self.delivery_otp = str(secrets.randbelow(899999) + 100000)
                
            if not self.merchant_otp:
                self.merchant_otp = str(secrets.randbelow(899999) + 100000)
                
        # If the object already has a .pk, it's an update (like status change).
        # The code above will be skipped, keeping the original OTPs intact.
        super().save(*args, **kwargs)

class ResturantOrderItem(models.Model):
    order = models.ForeignKey(ResturantOrder, related_name='items', on_delete=models.CASCADE)
    food = models.ForeignKey(Food, on_delete=models.PROTECT)
    quantity = models.PositiveIntegerField(default=1)
    price_at_purchase = models.DecimalField(max_digits=10, decimal_places=2)
    note = models.CharField(max_length=255, blank=True, help_text="e.g., No onions")

    def __str__(self):
        return f"{self.food.name} (x{self.quantity})"
    
class EcommerceFinancialTransaction(models.Model):
    order = models.OneToOneField(EcommerceOrder, on_delete=models.CASCADE, related_name='ledger')
    
  
    site_commission_from_merchant = models.DecimalField(max_digits=10, decimal_places=2)
    

    total_delivery_charge = models.DecimalField(max_digits=10, decimal_places=2)

    site_delivery_commission = models.DecimalField(max_digits=10, decimal_places=2)

    delivery_boy_net_earnings = models.DecimalField(max_digits=10, decimal_places=2)
    
    merchant_net_payout = models.DecimalField(max_digits=10, decimal_places=2)


    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)


class ResturantFinancialTransaction(models.Model):  
    order = models.OneToOneField(ResturantOrder, on_delete=models.CASCADE, related_name='ledger')
    
    # 1. Platform Cut (Site Charge from Merchant)
    site_commission_from_merchant = models.DecimalField(max_digits=10, decimal_places=2)
    
    # 2. Delivery Charge Distribution
    total_delivery_charge = models.DecimalField(max_digits=10, decimal_places=2)
    site_delivery_commission = models.DecimalField(max_digits=10, decimal_places=2)
    delivery_boy_net_earnings = models.DecimalField(max_digits=10, decimal_places=2)
    merchant_net_payout = models.DecimalField(max_digits=10, decimal_places=2)  
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    
class MpesaPayment(models.Model):
    order = models.OneToOneField(EcommerceOrder, on_delete=models.CASCADE, related_name='payment_record')
    
    # M-Pesa specific identifiers
    merchant_request_id = models.CharField(max_length=100, unique=True)
    checkout_request_id = models.CharField(max_length=100, unique=True)
    
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    phone_number = models.CharField(max_length=15)
    
    # Tracking the response from Safaricom
    mpesa_receipt_number = models.CharField(max_length=50, null=True, blank=True)
    is_successful = models.BooleanField(default=False)
    raw_callback_data = models.JSONField(null=True, blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Payment for {self.order.order_id} - {self.mpesa_receipt_number}"

    def save(self, *args, **kwargs):
        from django.conf import settings
        is_mock = False
        if getattr(settings, 'DEBUG', False):
            if (self.checkout_request_id and self.checkout_request_id.startswith('mock-')) or \
               (self.merchant_request_id and self.merchant_request_id.startswith('mock-')):
                is_mock = True

        if is_mock and not self.is_successful:
            self.is_successful = True
            if not self.mpesa_receipt_number:
                import secrets
                self.mpesa_receipt_number = f"MCK{secrets.token_hex(4).upper()}"
            self.raw_callback_data = {"status": "SUCCESS", "mock": True}

        super().save(*args, **kwargs)

        if is_mock and self.is_successful:
            order = self.order
            if not order.is_paid:
                order.is_paid = True
                order.status = 'CONFIRMED'
                order.save()
                
                # Reduce stock
                for order_item in order.items.all():
                    if order_item.variant_id and order_item.variant:
                        order_item.variant.stock -= order_item.quantity
                        order_item.variant.save()
                    elif order_item.product_id and order_item.product:
                        order_item.product.total_stock -= order_item.quantity
                        order_item.product.save()
                        
                # Send email
                try:
                    from orders.utils import send_order_confirmation_email
                    send_order_confirmation_email(order, 'ecommerce')
                except Exception as e:
                    print(f"[MPESA-MOCK] Error sending ecommerce confirmation email: {e}")



class ResturantMpesaPayment(models.Model):
    order = models.OneToOneField(ResturantOrder, on_delete=models.CASCADE, related_name='payment_record')

    merchant_request_id = models.CharField(max_length=100, unique=True)
    checkout_request_id = models.CharField(max_length=100, unique=True)

    amount = models.DecimalField(max_digits=10, decimal_places=2)
    phone_number = models.CharField(max_length=15)

    mpesa_receipt_number = models.CharField(max_length=50, null=True, blank=True)
    is_successful = models.BooleanField(default=False)
    raw_callback_data = models.JSONField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Restaurant payment for {self.order.order_id} - {self.mpesa_receipt_number}"

    def save(self, *args, **kwargs):
        from django.conf import settings
        is_mock = False
        if getattr(settings, 'DEBUG', False):
            if (self.checkout_request_id and self.checkout_request_id.startswith('mock-')) or \
               (self.merchant_request_id and self.merchant_request_id.startswith('mock-')):
                is_mock = True

        if is_mock and not self.is_successful:
            self.is_successful = True
            if not self.mpesa_receipt_number:
                import secrets
                self.mpesa_receipt_number = f"MCK{secrets.token_hex(4).upper()}"
            self.raw_callback_data = {"status": "SUCCESS", "mock": True}

        super().save(*args, **kwargs)

        if is_mock and self.is_successful:
            order = self.order
            if not order.is_paid:
                order.is_paid = True
                order.status = 'CONFIRMED'
                order.save()
                
                try:
                    from orders.utils import send_order_confirmation_email
                    send_order_confirmation_email(order, 'restaurant')
                except Exception as e:
                    print(f"[MPESA-MOCK] Error sending restaurant confirmation email: {e}")

    
    
class UserPayout(models.Model):
    class PayoutRole(models.TextChoices):
        MERCHANT = 'MERCHANT', 'Merchant'
        DELIVERY = 'DELIVERY', 'Delivery Boy'

    user = models.ForeignKey('accounts.User', on_delete=models.CASCADE, related_name='payouts')
    order_transaction = models.ForeignKey(
        EcommerceFinancialTransaction,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='payouts',
    )
    resturant_order_transaction = models.ForeignKey(
        ResturantFinancialTransaction,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='payouts',
    )
    
    role = models.CharField(max_length=10, choices=PayoutRole.choices)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    
    # Reference for the B2C transfer (Business to Customer)
    transaction_reference = models.CharField(max_length=100, help_text="M-Pesa B2C Ref Number")
    
    is_completed = models.BooleanField(default=False)
    paid_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Payout of {self.amount} to {self.user.email} ({self.role})"


class BusBookingOrder(models.Model):
    class BookingStatus(models.TextChoices):
        PENDING = 'PENDING', 'Pending'
        OCCUPIED = 'OCCUPIED', 'Occupied'
        CONFIRMED = 'CONFIRMED', 'Confirmed'
        COMPLETED = 'COMPLETED', 'Completed'    
        CANCELLED = 'CANCELLED', 'Cancelled'

    booking_id = models.CharField(max_length=30, unique=True, editable=False)
    trip = models.ForeignKey('bus_service_app.Trip', on_delete=models.CASCADE, related_name='order_bookings')
    customer = models.ForeignKey('accounts.User', on_delete=models.CASCADE, related_name='bus_booking_orders')
    pickup_point = models.ForeignKey(
        'bus_service_app.TripPoint',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='pickup_order_bookings',
    )
    dropoff_point = models.ForeignKey(
        'bus_service_app.TripPoint',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='dropoff_order_bookings',
    )
    passenger_name = models.CharField(max_length=255)
    passenger_phone = models.CharField(max_length=15)
    seat_count = models.PositiveIntegerField(default=1)
    amount_per_seat = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    total_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0.00)
    status = models.CharField(max_length=20, choices=BookingStatus.choices, default=BookingStatus.PENDING)
    is_paid = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def save(self, *args, **kwargs):
        if not self.booking_id:
            self.booking_id = f"BUS-{now().strftime('%Y%m%d')}-{secrets.token_hex(3).upper()}"
        super().save(*args, **kwargs)

    def __str__(self):
        trip_name = self.trip.trip_name if self.trip else 'Trip'
        return f"{self.booking_id} - {trip_name}"


class BusBookingSeatOrder(models.Model):
    booking = models.ForeignKey(BusBookingOrder, on_delete=models.CASCADE, related_name='booking_seats')
    seat = models.ForeignKey('bus_service_app.Seat', on_delete=models.CASCADE, related_name='seat_order_bookings')

    class Meta:
        unique_together = ('booking', 'seat')

    def __str__(self):
        return f"{self.booking.booking_id} - {self.seat.seat_number}"


class BusBookingMpesaPayment(models.Model):
    booking = models.OneToOneField(BusBookingOrder, on_delete=models.CASCADE, related_name='payment_record')

    merchant_request_id = models.CharField(max_length=100, unique=True)
    checkout_request_id = models.CharField(max_length=100, unique=True)

    amount = models.DecimalField(max_digits=10, decimal_places=2)
    phone_number = models.CharField(max_length=15)

    mpesa_receipt_number = models.CharField(max_length=50, null=True, blank=True)
    is_successful = models.BooleanField(default=False)
    raw_callback_data = models.JSONField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Bus booking payment for {self.booking.booking_id} - {self.mpesa_receipt_number}"

    def save(self, *args, **kwargs):
        from django.conf import settings
        is_mock = False
        if getattr(settings, 'DEBUG', False):
            if (self.checkout_request_id and self.checkout_request_id.startswith('mock-')) or \
               (self.merchant_request_id and self.merchant_request_id.startswith('mock-')):
                is_mock = True

        if is_mock and not self.is_successful:
            self.is_successful = True
            if not self.mpesa_receipt_number:
                import secrets
                self.mpesa_receipt_number = f"MCK{secrets.token_hex(4).upper()}"
            self.raw_callback_data = {"status": "SUCCESS", "mock": True}

        super().save(*args, **kwargs)

        if is_mock and self.is_successful:
            booking = self.booking
            if not booking.is_paid:
                booking.is_paid = True
                booking.status = 'CONFIRMED'
                booking.save()
                
                try:
                    from orders.utils import send_order_confirmation_email
                    send_order_confirmation_email(booking, 'bus')
                except Exception as e:
                    print(f"[MPESA-MOCK] Error sending bus confirmation email: {e}")



class BusFinancialTransaction(models.Model):
    booking = models.OneToOneField(BusBookingOrder, on_delete=models.CASCADE, related_name='ledger')

    site_commission_from_owner = models.DecimalField(max_digits=10, decimal_places=2)
    total_amount = models.DecimalField(max_digits=12, decimal_places=2)
    owner_net_payout = models.DecimalField(max_digits=12, decimal_places=2)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Bus ledger {self.booking.booking_id}"


class HotelBookingOrder(models.Model):
    class BookingStatus(models.TextChoices):
        PENDING = 'PENDING', 'Pending'
        CONFIRMED = 'CONFIRMED', 'Confirmed'
        CANCELLED = 'CANCELLED', 'Cancelled'
        COMPLETED = 'COMPLETED', 'Completed'

    booking_id = models.CharField(max_length=30, unique=True, editable=False)
    customer = models.ForeignKey('accounts.User', on_delete=models.CASCADE, related_name='hotel_booking_orders')
    merchant = models.ForeignKey('accounts.MerchantProfile', on_delete=models.CASCADE, related_name='hotel_booking_orders')
    
    # Primary booking date and date range
    check_in_date = models.DateField(null=True, blank=True)
    check_out_date = models.DateField(null=True, blank=True)
    number_of_nights = models.PositiveIntegerField(default=1)
    number_of_guests = models.PositiveIntegerField(default=1)
    
    # Financial breakdown
    subtotal = models.DecimalField(max_digits=12, decimal_places=2, default=0.00)
    total_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0.00)
    
    # Guest's contact information
    guest_name = models.CharField(max_length=255, null=True, blank=True)
    guest_phone = models.CharField(max_length=15, null=True, blank=True)
    guest_email = models.EmailField(null=True, blank=True)
    special_requests = models.TextField(null=True, blank=True)
    
    status = models.CharField(max_length=20, choices=BookingStatus.choices, default=BookingStatus.PENDING)
    is_paid = models.BooleanField(default=False)
    paid_at = models.DateTimeField(null=True, blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def save(self, *args, **kwargs):
        if not self.booking_id:
            self.booking_id = f"HTL-{now().strftime('%Y%m%d')}-{secrets.token_hex(3).upper()}"
        
        # Calculate number of nights
        if self.check_in_date and self.check_out_date:
            self.number_of_nights = (self.check_out_date - self.check_in_date).days
            if self.number_of_nights <= 0:
                raise ValueError("Check-out date must be after check-in date")
        
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.booking_id} - {self.merchant.shop_name} ({self.check_in_date} to {self.check_out_date})"


class HotelBookingOrderItem(models.Model):
    """
    Represents individual room bookings within a hotel booking order.
    Each item can be a different room category for the same or different dates.
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    booking = models.ForeignKey(HotelBookingOrder, on_delete=models.CASCADE, related_name='booking_items')
    
    room_category = models.ForeignKey(
        'hotel_app.RoomCategory', 
        on_delete=models.PROTECT,
        related_name='hotel_booking_items'
    )
    assigned_room = models.ForeignKey(
        'hotel_app.Room',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='hotel_booking_items',
        help_text="System-assigned room"
    )
    
    quantity = models.PositiveIntegerField(default=1)  # Number of rooms of this category
    nightly_rate = models.DecimalField(max_digits=10, decimal_places=2)  # Price per night per room
    number_of_nights = models.PositiveIntegerField()
    subtotal = models.DecimalField(max_digits=12, decimal_places=2)  # quantity * nightly_rate * number_of_nights
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def save(self, *args, **kwargs):
        self.subtotal = self.quantity * self.nightly_rate * self.number_of_nights
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.room_category.name} x{self.quantity} - {self.booking.booking_id}"


class HotelBookingMpesaPayment(models.Model):
    """M-Pesa payment record for hotel bookings"""
    booking = models.OneToOneField(HotelBookingOrder, on_delete=models.CASCADE, related_name='payment_record')

    merchant_request_id = models.CharField(max_length=100, unique=True)
    checkout_request_id = models.CharField(max_length=100, unique=True)

    amount = models.DecimalField(max_digits=10, decimal_places=2)
    phone_number = models.CharField(max_length=15)

    mpesa_receipt_number = models.CharField(max_length=50, null=True, blank=True)
    is_successful = models.BooleanField(default=False)
    raw_callback_data = models.JSONField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Hotel payment {self.booking.booking_id} - {self.mpesa_receipt_number}"

    def save(self, *args, **kwargs):
        from django.conf import settings
        is_mock = False
        if getattr(settings, 'DEBUG', False):
            if (self.checkout_request_id and self.checkout_request_id.startswith('mock-')) or \
               (self.merchant_request_id and self.merchant_request_id.startswith('mock-')):
                is_mock = True

        if is_mock and not self.is_successful:
            self.is_successful = True
            if not self.mpesa_receipt_number:
                import secrets
                self.mpesa_receipt_number = f"MCK{secrets.token_hex(4).upper()}"
            self.raw_callback_data = {"status": "SUCCESS", "mock": True}

        super().save(*args, **kwargs)

        if is_mock and self.is_successful:
            booking = self.booking
            if not booking.is_paid:
                booking.is_paid = True
                booking.status = 'CONFIRMED'
                booking.save()
                
                try:
                    from orders.utils import send_order_confirmation_email
                    send_order_confirmation_email(booking, 'hotel')
                except Exception as e:
                    print(f"[MPESA-MOCK] Error sending hotel confirmation email: {e}")



class HotelFinancialTransaction(models.Model):
    """
    Tracks financial breakdown for hotel bookings including commissions.
    Similar to other service financial transactions.
    """
    booking = models.OneToOneField(HotelBookingOrder, on_delete=models.CASCADE, related_name='ledger')
    
    # Site commission from merchant (platform cut)
    site_commission_from_merchant = models.DecimalField(max_digits=10, decimal_places=2)
    
    # Total booking amount
    total_booking_amount = models.DecimalField(max_digits=12, decimal_places=2)
    
    # What hotel merchant receives after commission
    merchant_net_payout = models.DecimalField(max_digits=12, decimal_places=2)
    
    # Commission percentage applied (for reference)
    commission_percentage = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Hotel ledger {self.booking.booking_id}"


class OrderRefund(models.Model):
    class OrderType(models.TextChoices):
        ECOMMERCE = 'ECOMMERCE', 'Ecommerce'
        RESTAURANT = 'RESTAURANT', 'Restaurant'
        BUS = 'BUS', 'Bus'
        HOTEL = 'HOTEL', 'Hotel'

    class CancelledBy(models.TextChoices):
        CUSTOMER = 'CUSTOMER', 'Customer'
        OWNER = 'OWNER', 'Owner'

    class RefundStatus(models.TextChoices):
        COMPLETED = 'COMPLETED', 'Completed'
        NOT_REQUIRED = 'NOT_REQUIRED', 'Not Required'

    refund_id = models.CharField(max_length=30, unique=True, editable=False)
    order_type = models.CharField(max_length=20, choices=OrderType.choices)
    cancelled_by = models.CharField(max_length=20, choices=CancelledBy.choices)
    requested_by = models.ForeignKey('accounts.User', on_delete=models.CASCADE, related_name='order_refunds')

    ecommerce_order = models.OneToOneField(EcommerceOrder, on_delete=models.CASCADE, null=True, blank=True, related_name='refund_record')
    resturant_order = models.OneToOneField(ResturantOrder, on_delete=models.CASCADE, null=True, blank=True, related_name='refund_record')
    bus_booking_order = models.OneToOneField(BusBookingOrder, on_delete=models.CASCADE, null=True, blank=True, related_name='refund_record')
    hotel_booking_order = models.OneToOneField(HotelBookingOrder, on_delete=models.CASCADE, null=True, blank=True, related_name='refund_record')

    refund_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0.00)
    status = models.CharField(max_length=20, choices=RefundStatus.choices, default=RefundStatus.COMPLETED)
    reason = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        if not self.refund_id:
            self.refund_id = f"RFD-{now().strftime('%Y%m%d')}-{secrets.token_hex(3).upper()}"
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.refund_id} - {self.order_type}"
    
