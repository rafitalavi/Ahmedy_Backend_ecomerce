from django.contrib import admin
from django.utils.html import format_html
from .models import (
    EcommerceOrder, EcommerceOrderItem, EcommerceFinancialTransaction, 
    MpesaPayment, ResturantMpesaPayment, UserPayout,
    ResturantFinancialTransaction, ResturantOrder, ResturantOrderItem,
    BusBookingOrder, BusBookingSeatOrder, BusBookingMpesaPayment,
    BusFinancialTransaction, HotelBookingOrder, HotelBookingOrderItem,
    HotelBookingMpesaPayment, HotelFinancialTransaction, OrderRefund,
)

# ==============================================================================
# 1. INLINE CONFIGURATIONS
# ==============================================================================

class EcommerceOrderItemInline(admin.TabularInline):
    model = EcommerceOrderItem
    extra = 0
    fields = ('product', 'variant', 'color', 'quantity', 'price_at_purchase', 'customer_note')
    readonly_fields = ('price_at_purchase',)


class ResturantOrderItemInline(admin.TabularInline):
    model = ResturantOrderItem
    extra = 0
    fields = ('food', 'quantity', 'price_at_purchase', 'note')
    readonly_fields = ('price_at_purchase',)


class BusBookingSeatOrderInline(admin.TabularInline):
    model = BusBookingSeatOrder
    extra = 0


class HotelBookingOrderItemInline(admin.TabularInline):
    model = HotelBookingOrderItem
    extra = 0
    fields = ('room_category', 'assigned_room', 'quantity', 'nightly_rate', 'number_of_nights', 'subtotal')
    readonly_fields = ('subtotal',)


class EcommerceLedgerInline(admin.StackedInline):
    model = EcommerceFinancialTransaction
    can_delete = False
    verbose_name = "Financial Ledger Link"
    classes = ('collapse',)


class ResturantLedgerInline(admin.StackedInline):
    model = ResturantFinancialTransaction
    can_delete = False
    verbose_name = "Financial Ledger Link"
    classes = ('collapse',)

# ==============================================================================
# 2. CORE MODEL ADMIN CONFIGURATIONS
# ==============================================================================

@admin.register(EcommerceOrder)
class EcommerceOrderAdmin(admin.ModelAdmin):
    list_display = ('order_id', 'customer', 'merchant', 'total_amount_formatted', 'status', 'is_paid', 'created_at')
    list_filter = ('status', 'is_paid', 'created_at')
    search_fields = ('order_id', 'customer__email', 'merchant__store_name', 'receiver_otp')
    readonly_fields = ('order_id', 'receiver_otp', 'merchant_otp', 'created_at')
    date_hierarchy = 'created_at'
    inlines = [EcommerceOrderItemInline, EcommerceLedgerInline]
    
    fieldsets = (
        ('Order Tracking Info', {'fields': ('order_id', 'status', 'is_paid', 'created_at')}),
        ('Parties Involved', {'fields': ('customer', 'merchant', 'delivery_address')}),
        ('Financial Snapshots', {'fields': ('subtotal', 'delivery_fee', 'total_amount')}),
        ('Logistics & Security OTPs', {
            'fields': ('shipping_address', 'receiver_otp', 'merchant_otp'),
            'classes': ('collapse',),
        }),
    )

    def get_queryset(self, request):
        return super().get_queryset(request).select_related('customer', 'merchant')

    @admin.display(description="Total Amount")
    def total_amount_formatted(self, obj):
        return f"KES {obj.total_amount:,.2f}"


@admin.register(ResturantOrder)
class ResturantOrderAdmin(admin.ModelAdmin):
    list_display = ('order_id', 'customer', 'merchant', 'total_amount_formatted', 'status', 'is_paid', 'created_at')
    list_filter = ('status', 'is_paid', 'created_at')
    search_fields = ('order_id', 'customer__email', 'merchant__store_name')
    readonly_fields = ('order_id', 'delivery_otp', 'merchant_otp', 'created_at')
    date_hierarchy = 'created_at'
    inlines = [ResturantOrderItemInline, ResturantLedgerInline]

    fieldsets = (
        ('Order Tracking Info', {'fields': ('order_id', 'status', 'is_paid', 'created_at')}),
        ('Parties Involved', {'fields': ('customer', 'merchant', 'delivery_address')}),
        ('Financial Snapshots', {'fields': ('total_amount', 'delivery_fee')}),
        ('Logistics & Security OTPs', {
            'fields': ('delivery_otp', 'merchant_otp'),
            'classes': ('collapse',),
        }),
    )

    def get_queryset(self, request):
        return super().get_queryset(request).select_related('customer', 'merchant')

    @admin.display(description="Total Amount")
    def total_amount_formatted(self, obj):
        return f"KES {obj.total_amount:,.2f}"


@admin.register(BusBookingOrder)
class BusBookingOrderAdmin(admin.ModelAdmin):
    list_display = ('booking_id', 'customer', 'trip', 'passenger_name', 'seat_count', 'total_amount_formatted', 'status', 'is_paid')
    list_filter = ('status', 'is_paid', 'created_at', 'trip__trip_name')
    search_fields = ('booking_id', 'customer__email', 'passenger_name', 'passenger_phone')
    readonly_fields = ('booking_id', 'created_at', 'updated_at')
    date_hierarchy = 'created_at'
    inlines = [BusBookingSeatOrderInline]

    def get_queryset(self, request):
        return super().get_queryset(request).select_related('customer', 'trip')

    @admin.display(description="Total Amount")
    def total_amount_formatted(self, obj):
        return f"KES {obj.total_amount:,.2f}"


@admin.register(HotelBookingOrder)
class HotelBookingOrderAdmin(admin.ModelAdmin):
    list_display = ('booking_id', 'customer', 'hotel_merchant_display', 'check_in_date', 'check_out_date', 'total_amount_formatted', 'status', 'is_paid')
    list_filter = ('status', 'is_paid', 'check_in_date', 'check_out_date')
    search_fields = ('booking_id', 'customer__email', 'guest_name', 'guest_phone', 'merchant__shop_name')
    readonly_fields = ('booking_id', 'number_of_nights', 'paid_at', 'created_at', 'updated_at')
    date_hierarchy = 'created_at'
    inlines = [HotelBookingOrderItemInline]

    fieldsets = (
        ('Booking Metadata', {'fields': ('booking_id', 'status', 'is_paid', 'paid_at')}),
        ('Parties Involved', {'fields': ('customer', 'merchant')}),
        ('Stay Metrics', {'fields': ('check_in_date', 'check_out_date', 'number_of_nights', 'number_of_guests')}),
        ('Financial Breakdowns', {'fields': ('subtotal', 'total_amount')}),
        ('Guest & Stay Manifest Info', {
            'fields': ('guest_name', 'guest_phone', 'guest_email', 'special_requests'),
            'classes': ('collapse',),
        }),
    )

    def get_queryset(self, request):
        return super().get_queryset(request).select_related('customer', 'merchant')

    @admin.display(description="Merchant / Hotel")
    def hotel_merchant_display(self, obj):
        return obj.merchant.shop_name

    @admin.display(description="Total Amount")
    def total_amount_formatted(self, obj):
        return f"KES {obj.total_amount:,.2f}"


@admin.register(UserPayout)
class UserPayoutAdmin(admin.ModelAdmin):
    list_display = ('transaction_reference', 'user', 'role', 'amount_formatted', 'is_completed', 'paid_at')
    list_filter = ('role', 'is_completed', 'paid_at')
    search_fields = ('transaction_reference', 'user__email')
    readonly_fields = ('paid_at',)
    actions = ['mark_payouts_as_completed']

    def get_queryset(self, request):
        return super().get_queryset(request).select_related('user')

    @admin.display(description="Amount")
    def amount_formatted(self, obj):
        return f"KES {obj.amount:,.2f}"

    @admin.action(description="Mark selected payouts as complete")
    def mark_payouts_as_completed(self, request, queryset):
        rows_updated = queryset.update(is_completed=True)
        self.message_user(request, f"{rows_updated} payouts successfully updated to complete.")


@admin.register(OrderRefund)
class OrderRefundAdmin(admin.ModelAdmin):
    list_display = ('refund_id', 'order_type', 'cancelled_by', 'requested_by', 'refund_amount_formatted', 'status', 'created_at')
    list_filter = ('order_type', 'cancelled_by', 'status', 'created_at')
    search_fields = ('refund_id', 'requested_by__email', 'reason')
    readonly_fields = ('refund_id', 'created_at')
    
    fieldsets = (
        ('Refund Identifiers', {'fields': ('refund_id', 'order_type', 'status', 'created_at')}),
        ('Cancellation Manifest', {'fields': ('cancelled_by', 'requested_by', 'reason')}),
        ('Financial Assessment', {'fields': ('refund_amount',)}),
        ('Associated Orders Reference Links', {
            'fields': ('ecommerce_order', 'resturant_order', 'bus_booking_order', 'hotel_booking_order'),
            'classes': ('collapse',),
        }),
    )

    def get_queryset(self, request):
        return super().get_queryset(request).select_related('requested_by')

    @admin.display(description="Refund Amount")
    def refund_amount_formatted(self, obj):
        return f"KES {obj.refund_amount:,.2f}"

# ==============================================================================
# 3. GLOBAL POLYMORPHIC MODEL ENGINE REGISTRATIONS
# ==============================================================================

@admin.register(MpesaPayment, ResturantMpesaPayment, BusBookingMpesaPayment, HotelBookingMpesaPayment)
class GlobalMpesaPaymentAdmin(admin.ModelAdmin):
    list_display = ('mpesa_receipt_number', 'amount_formatted', 'phone_number', 'is_successful', 'created_at')
    list_filter = ('is_successful', 'created_at')
    search_fields = ('mpesa_receipt_number', 'merchant_request_id', 'checkout_request_id', 'phone_number')
    readonly_fields = ('merchant_request_id', 'checkout_request_id', 'amount', 'phone_number', 'mpesa_receipt_number', 'is_successful', 'raw_callback_data', 'created_at')
    date_hierarchy = 'created_at'

    @admin.display(description="Amount Paid")
    def amount_formatted(self, obj):
        return f"KES {obj.amount:,.2f}"


@admin.register(EcommerceFinancialTransaction, ResturantFinancialTransaction)
class GlobalOrderLedgerAdmin(admin.ModelAdmin):
    list_display = ('id', 'order', 'site_commission_from_merchant', 'merchant_net_payout', 'delivery_boy_net_earnings', 'created_at')
    search_fields = ('order__order_id', 'order__customer__email')
    readonly_fields = ('created_at', 'updated_at')
    date_hierarchy = 'created_at'

    def get_queryset(self, request):
        return super().get_queryset(request).select_related('order')


@admin.register(BusFinancialTransaction)
class BusFinancialTransactionAdmin(admin.ModelAdmin):
    list_display = ('booking', 'site_commission_from_owner', 'total_amount', 'owner_net_payout', 'created_at')
    search_fields = ('booking__booking_id', 'booking__customer__email')
    readonly_fields = ('created_at', 'updated_at')
    date_hierarchy = 'created_at'

    def get_queryset(self, request):
        return super().get_queryset(request).select_related('booking')


@admin.register(HotelFinancialTransaction)
class HotelFinancialTransactionAdmin(admin.ModelAdmin):
    list_display = ('booking', 'site_commission_from_merchant', 'total_booking_amount', 'merchant_net_payout', 'commission_percentage', 'created_at')
    search_fields = ('booking__booking_id', 'booking__customer__email')
    readonly_fields = ('created_at', 'updated_at')
    date_hierarchy = 'created_at'

    def get_queryset(self, request):
        return super().get_queryset(request).select_related('booking')