
from rest_framework.response import Response
from rest_framework import status, permissions
from django.shortcuts import get_object_or_404
from rest_framework.views import APIView
from rest_framework.pagination import PageNumberPagination
from django.db.models import Q
from decimal import Decimal
from django.utils.timezone import now
from site_comission.models import CommissionConfig

class StandardResultsSetPagination(PageNumberPagination):
    page_size = 10                  # Default products per page
    page_size_query_param = 'page_size'
    max_page_size = 100

# class BaseAPIView(APIView):
#     """
#     Standardized response helper to keep code DRY and consistent.
#     """
#     def send_response(self, success=True, message="", data=None, status_code=status.HTTP_200_OK):
#         return Response({
#             "success": success,
#             "message": message,
#             "data": data
#         }, status=status_code)


class BaseAPIView(APIView):
    def send_response(self, success=True, message="", data=None, status_code=status.HTTP_200_OK):
        return Response({
            "success": success,
            "message": message,
            "results": data if success else None,
            "errors": data if not success else None
        }, status=status_code)


# ==================== Hotel Booking Commission Functions ====================

def get_hotel_commission_config():
    """
    Retrieve the commission configuration for hotel bookings.
    Try 'HOTEL' first, then fallback to default.
    """
    try:
        return CommissionConfig.objects.get(
            target=CommissionConfig.TargetType.MERCHANT_HOTEL,
            is_active=True,
        )
    except CommissionConfig.DoesNotExist:
        return None


def calculate_hotel_commission(total_amount, merchant_id=None):
    """
    Calculate commission for hotel booking based on CommissionConfig.
    
    Args:
        total_amount: Decimal - Total booking amount
        merchant_id: UUID - Optional merchant ID for merchant-specific commission
    
    Returns:
        {
            'total_amount': Decimal,
            'commission_amount': Decimal,
            'commission_percentage': Decimal,
            'merchant_net_payout': Decimal
        }
    """
    config = get_hotel_commission_config()
    
    if not config:
        commission_value = Decimal('10.00')
        commission_type = CommissionConfig.FeeType.PERCENTAGE
    else:
        commission_value = config.value or Decimal('0')
        commission_type = config.fee_type
    
    total_amount = Decimal(str(total_amount))
    
    if commission_type == CommissionConfig.FeeType.PERCENTAGE:
        commission_amount = (total_amount * commission_value) / 100
        commission_percentage = commission_value
    else:
        commission_amount = commission_value
        commission_percentage = Decimal('0.00')

    if commission_amount < Decimal('0.00'):
        commission_amount = Decimal('0.00')
    if commission_amount > total_amount:
        commission_amount = total_amount
    
    merchant_net_payout = total_amount - commission_amount
    
    return {
        'total_amount': total_amount,
        'commission_amount': commission_amount,
        'commission_percentage': commission_percentage,
        'merchant_net_payout': merchant_net_payout,
        'commission_type': commission_type,
    }


def create_hotel_financial_transaction(booking):
    """
    Create a financial transaction record for a hotel booking.
    This tracks commission and payouts.
    
    Args:
        booking: HotelBookingOrder instance
    
    Returns:
        HotelFinancialTransaction instance
    """
    from orders.models import HotelFinancialTransaction
    
    commission_data = calculate_hotel_commission(booking.total_amount)
    
    transaction = HotelFinancialTransaction.objects.create(
        booking=booking,
        total_booking_amount=booking.total_amount,
        site_commission_from_merchant=commission_data['commission_amount'],
        merchant_net_payout=commission_data['merchant_net_payout'],
        commission_percentage=commission_data['commission_percentage']
    )
    
    return transaction