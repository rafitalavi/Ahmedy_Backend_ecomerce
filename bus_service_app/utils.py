
from rest_framework.response import Response
from rest_framework import status, permissions
from django.shortcuts import get_object_or_404
from rest_framework.views import APIView
from rest_framework.pagination import PageNumberPagination
from django.db.models import Q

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

class IsBusMerchant(permissions.BasePermission):
    """Custom permission to only allow Bus Merchants to access resources."""
    def has_permission(self, request, view):
        return (
            request.user.is_authenticated and 
            request.user.role == 'MERCHANT' and 
            hasattr(request.user, 'merchant_profile') and
            request.user.merchant_profile.merchant_type == 'BUS'
        )

class BusMerchantBaseView(BaseAPIView):
    """Helper base class to ensure only Bus merchants proceed."""
    permission_classes = [IsBusMerchant]

    def _check_merchant_permissions(self, request):
        user = request.user
        if not (user.is_authenticated and 
                hasattr(user, 'merchant_profile') and 
                user.merchant_profile.merchant_type == 'BUS'):
            return False
        return True

    def permission_denied_response(self):
        return self.send_response(
            message="Access denied. Only Bus merchants allowed.", 
            status_code=status.HTTP_403_FORBIDDEN
        )