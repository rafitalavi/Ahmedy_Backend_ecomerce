from django.contrib import admin
from .models import (
    EcommerceOrder, 
    EcommerceOrderItem, 
    EcommerceFinancialTransaction, 
    MpesaPayment, 
    ResturantMpesaPayment,
    UserPayout,
    ResturantFinancialTransaction,
    ResturantOrder,
    ResturantOrderItem,
    BusBookingOrder,
    BusBookingSeatOrder,
    BusBookingMpesaPayment,
    BusFinancialTransaction,
    HotelBookingOrder,
    OrderRefund,
)

class OrderItemInline(admin.TabularInline):
    model = EcommerceOrderItem
    extra = 0
    fields = ('product', 'variant', 'color', 'quantity', 'price_at_purchase', 'customer_note')
    readonly_fields = ('price_at_purchase',)

class FinancialTransactionInline(admin.StackedInline):
    model = EcommerceFinancialTransaction
    extra = 0
    can_delete = False
    verbose_name = "Financial Ledger"

class MpesaPaymentInline(admin.TabularInline):
    model = MpesaPayment
    extra = 0
    can_delete = False
    readonly_fields = ('merchant_request_id', 'checkout_request_id', 'amount', 'mpesa_receipt_number', 'is_successful')

@admin.register(EcommerceOrder)
class EcommerceOrderAdmin(admin.ModelAdmin):
    # Summary list view
    list_display = (
        'order_id', 'customer', 'merchant', 'total_amount', 
        'status', 'is_paid', 'created_at'
    )
    list_filter = ('status', 'is_paid', 'created_at')
    search_fields = ('order_id', 'customer__email', 'merchant__store_name', 'receiver_otp')
    readonly_fields = ('order_id', 'receiver_otp', 'merchant_otp', 'created_at')
    
    # Organization of the detail page
    fieldsets = (
        ('Order Info', {
            'fields': ('order_id', 'status', 'is_paid', 'created_at')
        }),
        ('Parties Involved', {
            'fields': ('customer', 'merchant')
        }),
        ('Financials', {
            'fields': ('subtotal', 'delivery_fee', 'total_amount')
        }),
        ('Logistics & Security', {
            'fields': ('shipping_address', 'receiver_otp', 'merchant_otp'),
            'classes': ('collapse',),
        }),
    )

    # Adding related models to the view
    inlines = [OrderItemInline, FinancialTransactionInline, MpesaPaymentInline]

@admin.register(UserPayout)
class UserPayoutAdmin(admin.ModelAdmin):
    list_display = ('transaction_reference', 'user', 'role', 'amount', 'is_completed', 'paid_at')
    list_filter = ('role', 'is_completed')
    search_fields = ('transaction_reference', 'user__email')

# Registering these individually just in case you need to view them separately
admin.site.register(EcommerceFinancialTransaction)
admin.site.register(MpesaPayment)
admin.site.register(ResturantMpesaPayment)

admin.site.register(ResturantFinancialTransaction)
admin.site.register(ResturantOrder)
admin.site.register(ResturantOrderItem)
admin.site.register(BusBookingOrder)
admin.site.register(BusBookingSeatOrder)
admin.site.register(BusBookingMpesaPayment)
admin.site.register(BusFinancialTransaction)
admin.site.register(HotelBookingOrder)
admin.site.register(OrderRefund)