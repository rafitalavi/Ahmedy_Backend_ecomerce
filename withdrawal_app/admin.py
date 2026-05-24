from django.contrib import admin
from django.utils.timezone import now
from .models import WithdrawalRequest


@admin.register(WithdrawalRequest)
class WithdrawalRequestAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'user_display',
        'role',
        'amount_display',
        'phone_number',
        'status',
        'requested_at',
        'reviewed_at',
    )
    list_filter = ('status', 'role', 'requested_at')
    search_fields = ('user__email', 'user__full_name', 'phone_number')
    readonly_fields = (
        'user', 'role', 'amount', 'phone_number',
        'requested_at', 'reviewed_at', 'reviewed_by',
    )
    list_per_page = 25
    date_hierarchy = 'requested_at'

    fieldsets = (
        ('Request Details', {
            'fields': ('user', 'role', 'amount', 'phone_number'),
        }),
        ('Status', {
            'fields': ('status', 'admin_note'),
        }),
        ('Review Info', {
            'fields': ('requested_at', 'reviewed_at', 'reviewed_by'),
            'classes': ('collapse',),
        }),
    )

    actions = ['approve_selected', 'reject_selected']

    # ── Custom display columns ──────────────────────────────

    @admin.display(description='User', ordering='user__email')
    def user_display(self, obj):
        name = obj.user.full_name or obj.user.email
        return f"{name} ({obj.user.email})"

    @admin.display(description='Amount')
    def amount_display(self, obj):
        return f"{obj.amount:,.2f}"

    # ── Bulk admin actions ──────────────────────────────────

    @admin.action(description='✅ Approve selected withdrawal requests')
    def approve_selected(self, request, queryset):
        pending = queryset.filter(status=WithdrawalRequest.Status.PENDING)
        count = pending.update(
            status=WithdrawalRequest.Status.APPROVED,
            reviewed_at=now(),
            reviewed_by=request.user,
        )
        self.message_user(request, f'{count} withdrawal request(s) approved.')

    @admin.action(description='❌ Reject selected withdrawal requests')
    def reject_selected(self, request, queryset):
        pending = queryset.filter(status=WithdrawalRequest.Status.PENDING)
        count = pending.update(
            status=WithdrawalRequest.Status.REJECTED,
            reviewed_at=now(),
            reviewed_by=request.user,
        )
        self.message_user(request, f'{count} withdrawal request(s) rejected.')

    # ── Auto-fill reviewed_by on individual save ────────────

    def save_model(self, request, obj, form, change):
        if change and 'status' in form.changed_data:
            if obj.status in (WithdrawalRequest.Status.APPROVED, WithdrawalRequest.Status.REJECTED):
                obj.reviewed_at = now()
                obj.reviewed_by = request.user
        super().save_model(request, obj, form, change)
