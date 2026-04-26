from django.shortcuts import render

# Create your views here.
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.shortcuts import get_object_or_404
from .models import Bus ,Trip
from .serializers import BusSerializer,TripSerializer
from .utils import  StandardResultsSetPagination ,BusMerchantBaseView






from django.shortcuts import get_object_or_404
from rest_framework import status
from .models import Bus
from .serializers import BusSerializer

class BusManagerAPIView(BusMerchantBaseView):
    pagination_class = StandardResultsSetPagination

    def get(self, request, pk=None):
        # Ensure merchants only see their own fleet
        merchant = request.user.merchant_profile
        
        if pk:
            bus = get_object_or_404(Bus, pk=pk, merchant=merchant)
            serializer = BusSerializer(bus)
            return self.send_response(
                message="Bus retrieved successfully", 
                data=serializer.data
            )
        
        # Filter by current merchant
        queryset = Bus.objects.filter(merchant=merchant).order_by('-created_at')
        
        # Optional: Add search by registration number
        search = request.query_params.get('search')
        if search:
            queryset = queryset.filter(registration_number__icontains=search)
        
        paginator = self.pagination_class()
        page = paginator.paginate_queryset(queryset, request)
        
        if page is not None:
            serializer = BusSerializer(page, many=True)
            return paginator.get_paginated_response(serializer.data)

        serializer = BusSerializer(queryset, many=True)
        return self.send_response(message="Buses retrieved", data=serializer.data)

    def post(self, request):
        if not self.check_permissions(request):
            return self.permission_denied_response()

        serializer = BusSerializer(data=request.data)
        if serializer.is_valid():
            # Automatically link the bus to the logged-in merchant
            serializer.save(merchant=request.user.merchant_profile)
            return self.send_response(
                success=True,
                message="Bus Added Successfully!", 
                data=serializer.data, 
                status_code=status.HTTP_201_CREATED
            )
        return self.send_response(
            success=False, 
            message="Validation Failed", 
            data=serializer.errors, 
            status_code=status.HTTP_400_BAD_REQUEST
        )

    def patch(self, request, pk):
        if not self.check_permissions(request):
            return self.permission_denied_response()

        # Secure the update: check if this bus belongs to the merchant
        bus = get_object_or_404(Bus, pk=pk, merchant=request.user.merchant_profile)
        serializer = BusSerializer(bus, data=request.data, partial=True)
        
        if serializer.is_valid():
            serializer.save()
            return self.send_response(
                message="Bus updated successfully!", 
                data=serializer.data
            )
        
        return self.send_response(
            success=False, 
            message="Update failed", 
            data=serializer.errors, 
            status_code=status.HTTP_400_BAD_REQUEST
        )

    def delete(self, request, pk):
        if not self.check_permissions(request):
            return self.permission_denied_response()

        # Secure the deletion
        bus = get_object_or_404(Bus, pk=pk, merchant=request.user.merchant_profile)
        bus.delete()
        return self.send_response(message="Bus and associated seats deleted.")
    
 

class TripManagerAPIView(BusMerchantBaseView):
    pagination_class = StandardResultsSetPagination

    def get(self, request, pk=None):
        # Merchants only see their own trips
        merchant = request.user.merchant_profile
        
        if pk:
            trip = get_object_or_404(Trip, pk=pk, merchant=merchant)
            serializer = TripSerializer(trip)
            return self.send_response(message="Trip retrieved", data=serializer.data)
        
        queryset = Trip.objects.filter(merchant=merchant).order_by('-trip_date')
        
        # Support for the "Search buses" bar in your UI
        search = request.query_params.get('search')
        if search:
            queryset = queryset.filter(trip_name__icontains=search)

        paginator = self.pagination_class()
        page = paginator.paginate_queryset(queryset, request)
        
        if page is not None:
            serializer = TripSerializer(page, many=True)
            return paginator.get_paginated_response(serializer.data)

        serializer = TripSerializer(queryset, many=True)
        return self.send_response(message="Trips retrieved", data=serializer.data)

    def post(self, request):
        if not self.check_permissions(request):
            return self.permission_denied_response()

        merchant = request.user.merchant_profile
        bus_id = request.data.get('bus')

        # Security Check: Ensure the bus belongs to this merchant
        if not Bus.objects.filter(id=bus_id, merchant=merchant).exists():
            return self.send_response(
                success=False, 
                message="Unauthorized: This bus does not belong to your profile.", 
                status_code=status.HTTP_403_FORBIDDEN
            )

        serializer = TripSerializer(data=request.data)
        if serializer.is_valid():
            # Inject the merchant profile automatically
            serializer.save(merchant=merchant)
            return self.send_response(
                success=True,
                message="Trip Created Successfully!", 
                data=serializer.data, 
                status_code=status.HTTP_201_CREATED
            )
        return self.send_response(success=False, data=serializer.errors, status_code=status.HTTP_400_BAD_REQUEST)

    def patch(self, request, pk):
        if not self.check_permissions(request):
            return self.permission_denied_response()

        trip = get_object_or_404(Trip, pk=pk, merchant=request.user.merchant_profile)
        serializer = TripSerializer(trip, data=request.data, partial=True)
        
        if serializer.is_valid():
            serializer.save()
            return self.send_response(message="Trip updated successfully!", data=serializer.data)
        return self.send_response(success=False, data=serializer.errors, status_code=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, pk):
        if not self.check_permissions(request):
            return self.permission_denied_response()

        trip = get_object_or_404(Trip, pk=pk, merchant=request.user.merchant_profile)
        trip.delete()
        return self.send_response(message="Trip deleted successfully.")