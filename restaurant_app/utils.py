from rest_framework.response import Response
from rest_framework import status
from rest_framework import permissions
from rest_framework.views import APIView       
from django.db.models import FloatField, ExpressionWrapper, F
from django.db.models.functions import ACos, Cos, Radians, Sin
from .models import MerchantProfile

from math import radians, cos, sin, asin, sqrt

def calculate_distance(lat1, lon1, lat2, lon2):
    # Haversine formula to find distance in KM
    R = 6371 
    dlat = radians(lat2 - lat1)
    dlon = radians(lon2 - lon1)
    a = sin(dlat/2)**2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlon/2)**2
    return R * 2 * asin(sqrt(a))


class BaseAPIView(APIView):
    def send_response(self, success=True, message="", data=None, status_code=status.HTTP_200_OK):
        return Response({
            "success": success,
            "message": message,
            "results": data if success else None,
            "errors": data if not success else None
        }, status=status_code)


class IsRestaurantMerchant(permissions.BasePermission):
    """
    Allows access only to merchants with merchant_type 'RESTAURANT'.
    """
    message = "Access denied. Only Restaurant Merchants can manage these items."

    def has_permission(self, request, view):
        # 1. Check if user is logged in
        if not (request.user and request.user.is_authenticated):
            return False
            
        # 2. Check if merchant_profile exists and type is RESTAURANT
        try:
            return request.user.merchant_profile.merchant_type == 'RESTAURANT'
        except AttributeError:
            # This triggers if merchant_profile doesn't exist (e.g. for Admin or Customer)
            return False
class CustomResponseMixin:
    def success_response(self, data=None, message="Success", status_code=status.HTTP_200_OK):
        return Response({
            "status": "success",
            "message": message,
            "data": data
        }, status=status_code)

    def error_response(self, errors=None, message="Error", status_code=status.HTTP_400_BAD_REQUEST):
        return Response({
            "status": "error",
            "message": message,
            "errors": errors
        }, status=status_code)
        


def get_nearby_merchants(latitude, longitude, radius_km=1.0, merchant_type='RESTAURANT'):
    """
    Returns a queryset of merchants within a specific radius using Haversine formula.
    """
    # 6371 is the Earth's radius in kilometers
    distance_formula = ExpressionWrapper(
        6371 * ACos(
            Cos(Radians(latitude)) * Cos(Radians(F('latitude'))) * Cos(Radians(F('longitude')) - Radians(longitude)) + 
            Sin(Radians(latitude)) * Sin(Radians(F('latitude')))
        ),
        output_field=FloatField()
    )

    return MerchantProfile.objects.filter(
        merchant_type=merchant_type,
        latitude__isnull=False,
        longitude__isnull=False
    ).annotate(
        distance=distance_formula
    ).filter(
        distance__lte=radius_km
    ).order_by('distance')