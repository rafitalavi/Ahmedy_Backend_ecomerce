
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



class BaseAPIView(APIView):
    def send_response(self, success=True, message="", data=None, status_code=status.HTTP_200_OK):
        return Response({
            "success": success,
            "message": message,
            "results": data if success else None,
            "errors": data if not success else None
        }, status=status_code)




def send_push_notification(user, title, message, data_payload=None, notification_type=None):
    print('------------------------------------')
    print(user, title, message, data_payload, notification_type)
    print('------------------------------------')
    # ... your firebase code ...
    pass