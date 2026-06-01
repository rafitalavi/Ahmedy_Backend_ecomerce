from decimal import Decimal

from django.db.models import Sum, Q
from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.models import MerchantProfile
from orders.models import (
    EcommerceFinancialTransaction,
    ResturantFinancialTransaction,
    HotelFinancialTransaction,
    BusFinancialTransaction,
)
from delivery_app.models import DeliveryTask

from .models import WithdrawalRequest
from .serializers import (
    WithdrawalRequestSerializer,
    EarningsSummarySerializer,
    TransactionItemSerializer,
    DeliveryTransactionItemSerializer,
)


# ──────────────────────────────────────────────────────────────
#  Helper: calculate total earned for any user
# ──────────────────────────────────────────────────────────────

def _merchant_total_earned(user):
    """
    Sum merchant_net_payout (or owner_net_payout for bus) across the
    correct FinancialTransaction model, filtered to completed/delivered
    paid orders only.
    """
    try:
        profile = user.merchant_profile
    except MerchantProfile.DoesNotExist:
        return Decimal('0.00')

    mtype = profile.merchant_type
    total = Decimal('0.00')

    if mtype == MerchantProfile.MerchantType.ECOMMERCE:
        total = (
            EcommerceFinancialTransaction.objects
            .filter(
                order__merchant=profile,
                order__status='DELIVERED',
                order__is_paid=True,
            )
            .aggregate(s=Sum('merchant_net_payout'))['s']
        ) or Decimal('0.00')

    elif mtype == MerchantProfile.MerchantType.RESTAURANT:
        total = (
            ResturantFinancialTransaction.objects
            .filter(
                order__merchant=profile,
                order__status='DELIVERED',
                order__is_paid=True,
            )
            .aggregate(s=Sum('merchant_net_payout'))['s']
        ) or Decimal('0.00')

    elif mtype == MerchantProfile.MerchantType.HOTEL:
        total = (
            HotelFinancialTransaction.objects
            .filter(
                booking__merchant=profile,
                booking__status='COMPLETED',
                booking__is_paid=True,
            )
            .aggregate(s=Sum('merchant_net_payout'))['s']
        ) or Decimal('0.00')

    elif mtype == MerchantProfile.MerchantType.BUS:
        # BusFinancialTransaction uses owner_net_payout
        # Bus bookings link through trip → merchant (MerchantProfile)
        total = (
            BusFinancialTransaction.objects
            .filter(
                booking__trip__merchant=profile,
                booking__status='COMPLETED',
                booking__is_paid=True,
            )
            .aggregate(s=Sum('owner_net_payout'))['s']
        ) or Decimal('0.00')

    return total


def _delivery_total_earned(user):
    """
    Sum delivery_boy_net_earnings from ecommerce + restaurant financial
    transactions where the related DeliveryTask courier is this user and
    the task is DELIVERED.
    """
    # Get all delivered task IDs for this courier
    delivered_tasks = DeliveryTask.objects.filter(
        courier=user,
        status=DeliveryTask.TaskStatus.DELIVERED,
    )

    ecommerce_total = Decimal('0.00')
    restaurant_total = Decimal('0.00')

    for task in delivered_tasks:
        order = task.order
        if order and hasattr(order, 'ledger'):
            ledger = order.ledger
            if isinstance(ledger, EcommerceFinancialTransaction):
                ecommerce_total += ledger.delivery_boy_net_earnings or Decimal('0.00')
            elif isinstance(ledger, ResturantFinancialTransaction):
                restaurant_total += ledger.delivery_boy_net_earnings or Decimal('0.00')

    return ecommerce_total + restaurant_total


def _total_withdrawn(user, role):
    """Sum of all APPROVED withdrawal amounts for the user + role."""
    return (
        WithdrawalRequest.objects
        .filter(user=user, role=role, status=WithdrawalRequest.Status.APPROVED)
        .aggregate(s=Sum('amount'))['s']
    ) or Decimal('0.00')


# ──────────────────────────────────────────────────────────────
#  API Views
# ──────────────────────────────────────────────────────────────

class EarningsSummaryView(APIView):
    """
    GET  /api/withdrawal/earnings/
    Returns total_earned, total_withdrawn, withdrawable_balance
    for the authenticated merchant or delivery boy.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user

        if user.role == 'MERCHANT':
            total_earned = _merchant_total_earned(user)
            role = WithdrawalRequest.RoleType.MERCHANT
        elif user.role == 'DELIVERY':
            total_earned = _delivery_total_earned(user)
            role = WithdrawalRequest.RoleType.DELIVERY
        else:
            return Response(
                {'detail': 'Only merchants and delivery personnel can view earnings.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        withdrawn = _total_withdrawn(user, role)
        data = {
            'total_earned': total_earned,
            'total_withdrawn': withdrawn,
            'withdrawable_balance': total_earned - withdrawn,
        }
        serializer = EarningsSummarySerializer(data)
        return Response(serializer.data)


class WithdrawalRequestListCreateView(generics.ListCreateAPIView):
    """
    GET   /api/withdrawal/requests/   → List user's withdrawal requests
    POST  /api/withdrawal/requests/   → Create a new withdrawal request
    """
    serializer_class = WithdrawalRequestSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return WithdrawalRequest.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        user = self.request.user

        # Determine role
        if user.role == 'MERCHANT':
            role = WithdrawalRequest.RoleType.MERCHANT
            total_earned = _merchant_total_earned(user)
        elif user.role == 'DELIVERY':
            role = WithdrawalRequest.RoleType.DELIVERY
            total_earned = _delivery_total_earned(user)
        else:
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied('Only merchants and delivery personnel can request withdrawals.')

        withdrawn = _total_withdrawn(user, role)
        withdrawable = total_earned - withdrawn
        amount = serializer.validated_data['amount']

        if amount <= Decimal('0'):
            from rest_framework.exceptions import ValidationError
            raise ValidationError({'amount': 'Amount must be greater than zero.'})

        if amount > withdrawable:
            from rest_framework.exceptions import ValidationError
            raise ValidationError({
                'amount': f'Insufficient balance. Your withdrawable balance is {withdrawable}.'
            })

        # Check for any existing PENDING request
        if WithdrawalRequest.objects.filter(user=user, status=WithdrawalRequest.Status.PENDING).exists():
            from rest_framework.exceptions import ValidationError
            raise ValidationError({
                'detail': 'You already have a pending withdrawal request. Please wait for it to be reviewed.'
            })

        serializer.save(user=user, role=role)


class MerchantTransactionListView(APIView):
    """
    GET  /api/withdrawal/transactions/
    Returns a list of all financial transactions for the authenticated merchant.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user

        if user.role != 'MERCHANT':
            return Response(
                {'detail': 'Only merchants can view transaction history.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        try:
            profile = user.merchant_profile
        except MerchantProfile.DoesNotExist:
            return Response(
                {'detail': 'Merchant profile not found.'},
                status=status.HTTP_404_NOT_FOUND,
            )

        mtype = profile.merchant_type
        transactions = []

        if mtype == MerchantProfile.MerchantType.ECOMMERCE:
            qs = (
                EcommerceFinancialTransaction.objects
                .filter(order__merchant=profile, order__status='DELIVERED', order__is_paid=True)
                .select_related('order')
                .order_by('-created_at')
            )
            for txn in qs:
                transactions.append({
                    'order_id': txn.order.order_id,
                    'order_type': 'ECOMMERCE',
                    'merchant_net_payout': txn.merchant_net_payout,
                    'site_commission': txn.site_commission_from_merchant,
                    'total_amount': txn.order.total_amount,
                    'date': txn.created_at,
                })

        elif mtype == MerchantProfile.MerchantType.RESTAURANT:
            qs = (
                ResturantFinancialTransaction.objects
                .filter(order__merchant=profile, order__status='DELIVERED', order__is_paid=True)
                .select_related('order')
                .order_by('-created_at')
            )
            for txn in qs:
                transactions.append({
                    'order_id': txn.order.order_id,
                    'order_type': 'RESTAURANT',
                    'merchant_net_payout': txn.merchant_net_payout,
                    'site_commission': txn.site_commission_from_merchant,
                    'total_amount': txn.order.total_amount,
                    'date': txn.created_at,
                })

        elif mtype == MerchantProfile.MerchantType.HOTEL:
            qs = (
                HotelFinancialTransaction.objects
                .filter(booking__merchant=profile, booking__status='COMPLETED', booking__is_paid=True)
                .select_related('booking')
                .order_by('-created_at')
            )
            for txn in qs:
                transactions.append({
                    'order_id': txn.booking.booking_id,
                    'order_type': 'HOTEL',
                    'merchant_net_payout': txn.merchant_net_payout,
                    'site_commission': txn.site_commission_from_merchant,
                    'total_amount': txn.total_booking_amount,
                    'date': txn.created_at,
                })

        elif mtype == MerchantProfile.MerchantType.BUS:
            qs = (
                BusFinancialTransaction.objects
                .filter(
                    booking__trip__merchant=profile,
                    booking__status='COMPLETED',
                    booking__is_paid=True,
                )
                .select_related('booking')
                .order_by('-created_at')
            )
            for txn in qs:
                transactions.append({
                    'order_id': txn.booking.booking_id,
                    'order_type': 'BUS',
                    'merchant_net_payout': txn.owner_net_payout,
                    'site_commission': txn.site_commission_from_owner,
                    'total_amount': txn.total_amount,
                    'date': txn.created_at,
                })

        serializer = TransactionItemSerializer(transactions, many=True)
        return Response(serializer.data)


class DeliveryTransactionListView(APIView):
    """
    GET  /api/withdrawal/delivery-transactions/
    Returns a list of all delivery earnings for the authenticated delivery boy.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user

        if user.role != 'DELIVERY':
            return Response(
                {'detail': 'Only delivery personnel can view delivery transactions.'},
                status=status.HTTP_403_FORBIDDEN,
            )

        # Get all delivered tasks for this courier
        delivered_tasks = DeliveryTask.objects.filter(
            courier=user,
            status=DeliveryTask.TaskStatus.DELIVERED,
        ).order_by('-delivered_at')

        transactions = []
        for task in delivered_tasks:
            order = task.order
            if order is None or not hasattr(order, 'ledger'):
                continue

            ledger = order.ledger

            if isinstance(ledger, EcommerceFinancialTransaction):
                order_type = 'ECOMMERCE'
                order_id = order.order_id
            elif isinstance(ledger, ResturantFinancialTransaction):
                order_type = 'RESTAURANT'
                order_id = order.order_id
            else:
                continue

            transactions.append({
                'order_id': order_id,
                'order_type': order_type,
                'delivery_earnings': ledger.delivery_boy_net_earnings or Decimal('0.00'),
                'total_delivery_charge': ledger.total_delivery_charge or Decimal('0.00'),
                'date': task.delivered_at or task.created_at,
            })

        serializer = DeliveryTransactionItemSerializer(transactions, many=True)
        return Response(serializer.data)
