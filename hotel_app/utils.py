
from rest_framework.response import Response
from rest_framework import status, permissions
from django.shortcuts import get_object_or_404
from rest_framework.views import APIView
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
        

class IsCustomer(permissions.BasePermission):
    """Custom permission to only allow Customers to post reviews."""
    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role == 'CUSTOMER'