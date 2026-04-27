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