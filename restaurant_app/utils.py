from rest_framework.response import Response
from rest_framework import status
from rest_framework import permissions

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