from django.contrib import admin
from .models import CommissionConfig

@admin.register(CommissionConfig)
class CommissionConfigAdmin(admin.ModelAdmin):
    list_display = ('target', 'value_display', 'fee_type', 'is_active', 'updated_at')
    list_filter = ('target', 'fee_type', 'is_active')
    list_editable = ('is_active',)
    search_fields = ('target',)

    @admin.display(description='Commission Value')
    def value_display(self, obj):
        if obj.fee_type == CommissionConfig.FeeType.PERCENTAGE:
            return f"{obj.value}%"
        return f"${obj.value}"

    fieldsets = (
        ('Target Configuration', {
            'fields': ('target', 'is_active'),
            'description': "Select the merchant type or role this commission applies to."
        }),
        ('Fee Details', {
            'fields': ('fee_type', 'value'),
            # FIX: Use 'description' instead of 'help_text'
            'description': "Note: For percentages, enter a number between 0 and 100. For fixed, enter the amount."
        }),
    )
    
from django.contrib import admin
from .models import DeliveryRate

@admin.register(DeliveryRate)
class DeliveryRateAdmin(admin.ModelAdmin):
    # Display columns: Country first, then the pricing components
    list_display = (
        'country', 
        'base_price_display', 
        'rate_per_km_display', 
        'min_fee_display', 
        'is_active'
    )
    
    # Filter by Country and Active status for quick management
    list_filter = ('country', 'is_active')
    
    # Allow toggling 'is_active' directly from the list view
    list_editable = ('is_active',)
    
    # Search by country name
    search_fields = ('country__country',)

    # --- Custom Display Methods to show Currency Codes ---

    @admin.display(description='Base Price')
    def base_price_display(self, obj):
        return f"{obj.country.currency_code} {obj.base_price}"

    @admin.display(description='Rate Per KM')
    def rate_per_km_display(self, obj):
        return f"{obj.country.currency_code} {obj.rate_per_km}/km"

    @admin.display(description='Min. Total Fee')
    def min_fee_display(self, obj):
        return f"{obj.country.currency_code} {obj.minimum_total_fee}"

    # Organize the form into logical sections (Fieldsets)
    fieldsets = (
        ('Regional Setting', {
            'fields': ('country', 'is_active'),
            'description': "Select the country this delivery pricing applies to."
        }),
        ('Pricing Components', {
            'fields': ('base_price', 'rate_per_km'),
            'description': "Formula: Total = Base Price + (Distance × Rate per KM)"
        }),
        ('Safety Limits', {
            'fields': ('minimum_total_fee',),
            'description': "The absolute minimum a customer will pay, even for very short distances."
        }),
    )