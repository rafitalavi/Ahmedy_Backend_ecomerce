from rest_framework import serializers
from .models import WithdrawalRequest


class WithdrawalRequestSerializer(serializers.ModelSerializer):
    """Serializer for creating and listing withdrawal requests."""

    user_email = serializers.CharField(source='user.email', read_only=True)
    user_name = serializers.CharField(source='user.full_name', read_only=True)
    role = serializers.CharField(source='user.role', read_only=True)
    class Meta:
        model = WithdrawalRequest
        fields = [
            'id',
            'user_email',
            'user_name',
            'role',
            'amount',
            'phone_number',
            'status',
            'admin_note',
            'requested_at',
            'reviewed_at',
            'bank_name',
            'account_number', 
            'account_holder_name',
        ]
        read_only_fields = [
            'id', 'user_email', 'user_name', 'role',
            'status', 'admin_note', 'requested_at', 'reviewed_at'
         
        ]


class EarningsSummarySerializer(serializers.Serializer):
    """Read-only summary of a user's financial position."""

    total_earned = serializers.DecimalField(max_digits=14, decimal_places=2)
    total_withdrawn = serializers.DecimalField(max_digits=14, decimal_places=2)
    withdrawable_balance = serializers.DecimalField(max_digits=14, decimal_places=2)


class TransactionItemSerializer(serializers.Serializer):
    """Individual transaction record for the merchant's transaction list."""

    order_id = serializers.CharField()
    order_type = serializers.CharField()
    merchant_net_payout = serializers.DecimalField(max_digits=12, decimal_places=2)
    site_commission = serializers.DecimalField(max_digits=12, decimal_places=2)
    total_amount = serializers.DecimalField(max_digits=12, decimal_places=2)
    date = serializers.DateTimeField()


class DeliveryTransactionItemSerializer(serializers.Serializer):
    """Individual transaction record for a delivery boy's transaction list."""

    order_id = serializers.CharField()
    order_type = serializers.CharField()
    delivery_earnings = serializers.DecimalField(max_digits=12, decimal_places=2)
    total_delivery_charge = serializers.DecimalField(max_digits=12, decimal_places=2)
    date = serializers.DateTimeField()

