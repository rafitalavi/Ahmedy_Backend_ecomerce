
from rest_framework.response import Response
from rest_framework import status, permissions
from django.shortcuts import get_object_or_404
from rest_framework.views import APIView
from rest_framework.pagination import PageNumberPagination
from django.db.models import Q

from math import radians, cos, sin, asin, sqrt

def calculate_distance(lat1, lon1, lat2, lon2):
    # Haversine formula to find distance in KM
    R = 6371 
    dlat = radians(lat2 - lat1)
    dlon = radians(lon2 - lon1)
    a = sin(dlat/2)**2 + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlon/2)**2
    return R * 2 * asin(sqrt(a))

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
            "data": data if success else None,
            "errors": data if not success else None
        }, status=status_code)



class IsEcommerceMerchant(permissions.BasePermission):
    """
    Check if the user is a Merchant, has the 'ECOMMERCE' type, 
    and (for edits) owns the product.
    """
    def has_permission(self, request, view):
        return (
            request.user.is_authenticated and 
            request.user.role == 'MERCHANT' and 
            hasattr(request.user, 'merchant_profile') and
            request.user.merchant_profile.merchant_type == 'ECOMMERCE'
        )

    def has_object_permission(self, request, view, obj):
        # If the object is a Product, check merchant ownership
        if hasattr(obj, 'merchant'):
            return obj.merchant == request.user.merchant_profile
        # If the object is a Variant, check via its product
        if hasattr(obj, 'product'):
            return obj.product.merchant == request.user.merchant_profile
        return False