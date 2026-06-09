from rest_framework.response import Response
from rest_framework import status, permissions
from django.shortcuts import get_object_or_404
from rest_framework.views import APIView
from datetime import datetime, timedelta
from django.db.models import Q
from .models import Room, RoomAvailability, RoomCategory
from decimal import Decimal

class BaseAPIView(APIView):
    def send_response(self, success=True, message="", data=None, status_code=status.HTTP_200_OK):
        return Response({
            "success": success,
            "message": message,
            "results": data if success else None,
            "data": data if success else None,
            "errors": data if not success else None
        }, status=status_code)
        

class IsCustomer(permissions.BasePermission):
    """Custom permission to only allow Customers to post reviews."""
    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role == 'CUSTOMER'


class IsHotelMerchant(permissions.BasePermission):
    """Custom permission to only allow Hotel Merchants to access resources."""
    def has_permission(self, request, view):
        return (
            request.user.is_authenticated and 
            request.user.role == 'MERCHANT' and 
            hasattr(request.user, 'merchant_profile') and
            request.user.merchant_profile.merchant_type == 'HOTEL'
        )


# ==================== Hotel Booking Utility Functions ====================

def get_date_range(check_in_date, check_out_date):
    """
    Generate list of all dates between check-in and check-out (inclusive of check-in, exclusive of check-out)
    e.g., 2026-03-26 to 2026-03-27 returns [2026-03-26]
    """
    if isinstance(check_in_date, str):
        check_in_date = datetime.strptime(check_in_date, '%Y-%m-%d').date()
    if isinstance(check_out_date, str):
        check_out_date = datetime.strptime(check_out_date, '%Y-%m-%d').date()
    
    current_date = check_in_date
    dates = []
    while current_date < check_out_date:
        dates.append(current_date)
        current_date += timedelta(days=1)
    return dates


def check_room_availability(room_id, check_in_date, check_out_date):
    """
    Check if a specific room is available for the entire stay period.
    Returns True if available, False otherwise.
    """
    date_range = get_date_range(check_in_date, check_out_date)
    unavailable = RoomAvailability.objects.filter(
        room_id=room_id,
        date__in=date_range,
        available_count__lte=0
    ).exists()
    return not unavailable


def get_available_rooms_by_category(merchant_id, category_id, check_in_date, check_out_date, quantity=1):
    """
    Find available rooms for a given category during the specified date range.
    Returns a list of available rooms or raises an error if not enough available.
    """
    rooms = Room.objects.filter(
        category_id=category_id,
        category__merchant_id=merchant_id,
        is_active=True
    ).values_list('id', flat=True)
    
    available_rooms = []
    
    for room_id in rooms:
        if check_room_availability(room_id, check_in_date, check_out_date):
            available_rooms.append(room_id)
            if len(available_rooms) >= quantity:
                break
    
    if len(available_rooms) < quantity:
        raise ValueError(
            f"Not enough available rooms in {category_id}. Requested: {quantity}, Available: {len(available_rooms)}"
        )
    
    return available_rooms[:quantity]


def reserve_rooms(room_ids, check_in_date, check_out_date):
    """
    Reserve rooms by updating their availability.
    Should be called after confirming payment.
    """
    date_range = get_date_range(check_in_date, check_out_date)
    
    for room_id in room_ids:
        for date in date_range:
            availability, created = RoomAvailability.objects.get_or_create(
                room_id=room_id,
                date=date,
                defaults={'available_count': 0}
            )
            
            if not created:
                availability.available_count -= 1
                availability.save()
    
    return True


def release_room_reservation(room_ids, check_in_date, check_out_date):
    """
    Release room reservations (used for cancellations).
    Increases availability count.
    """
    date_range = get_date_range(check_in_date, check_out_date)
    
    for room_id in room_ids:
        for date in date_range:
            availability, created = RoomAvailability.objects.get_or_create(
                room_id=room_id,
                date=date,
                defaults={'available_count': 1}
            )
            
            if not created:
                availability.available_count += 1
                availability.save()
    
    return True


def calculate_booking_cost(category_id, quantity, check_in_date, check_out_date):
    """
    Calculate total booking cost for a room category.
    Returns: {
        'category_id': uuid,
        'quantity': int,
        'nightly_rate': Decimal,
        'number_of_nights': int,
        'subtotal': Decimal
    }
    """
    category = RoomCategory.objects.get(id=category_id)
    date_range = get_date_range(check_in_date, check_out_date)
    number_of_nights = len(date_range)
    
    if number_of_nights <= 0:
        raise ValueError("Check-out date must be after check-in date")
    
    subtotal = category.cost_per_day * quantity * number_of_nights
    
    return {
        'category_id': str(category_id),
        'quantity': quantity,
        'nightly_rate': category.cost_per_day,
        'number_of_nights': number_of_nights,
        'subtotal': subtotal,
        'category_name': category.name
    }


def get_available_categories_and_prices(merchant_id, check_in_date, check_out_date):
    """
    Get all available room categories for a hotel with pricing for the date range.
    Only categories with at least one available room are returned.
    """
    categories = RoomCategory.objects.filter(
        merchant_id=merchant_id,
        is_active=True
    )
    
    results = []
    for category in categories:
        room_ids = Room.objects.filter(
            category=category,
            is_active=True
        ).values_list('id', flat=True)

        if not room_ids:
            continue

        available_count = 0
        for room_id in room_ids:
            if check_room_availability(room_id, check_in_date, check_out_date):
                available_count += 1

        if available_count <= 0:
            continue

        try:
            cost_info = calculate_booking_cost(category.id, 1, check_in_date, check_out_date)
            cost_info['available_rooms_count'] = available_count
            results.append(cost_info)
        except ValueError:
            continue
    
    return results
