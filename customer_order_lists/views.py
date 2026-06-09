from urllib import request
from django.shortcuts import get_object_or_404
from django.shortcuts import render
from .utils import BaseAPIView, StandardResultsSetPagination
from rest_framework import permissions
from orders.models import EcommerceOrder, ResturantOrder, HotelBookingOrder, BusBookingOrder
from .serializers import (
    EcommerceOrderSerializer, 
    EcommerceOrderDetailSerializer,
    HotelBookingOrderDetailSerializer,
    RestaurantOrderDetailSerializer,
    RestaurantOrderSerializer,      
    HotelBookingOrderSerializer,
    BusBookingOrderSerializer,
    BusBookingOrderDetailSerializer,
    CustomerRecentActivitySerializer
    )


class CustomerEcommerceOrderListView(BaseAPIView, StandardResultsSetPagination):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        status_filter = request.query_params.get('status')
        # Filter by customer and optionally by status (Active, Completed, Cancelled)
        queryset = EcommerceOrder.objects.filter(customer=request.user).order_by('-created_at')
        
        if status_filter:
            queryset = queryset.filter(status__iexact=status_filter)

        page = self.paginate_queryset(queryset, request, view=self)
        if page is not None:
            serializer = EcommerceOrderSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        
        serializer = EcommerceOrderSerializer(queryset, many=True)
        return self.send_response(data=serializer.data)

class CustomerEcommerceOrderDetailView(BaseAPIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, order_id):
        order = get_object_or_404(EcommerceOrder, order_id=order_id, customer=request.user)
        serializer = EcommerceOrderDetailSerializer(order)
        return self.send_response(data=serializer.data)
    
    
    
class CustomerRestaurantOrderListView(BaseAPIView, StandardResultsSetPagination):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        status_filter = request.query_params.get('status')
        queryset = ResturantOrder.objects.filter(customer=request.user).order_by('-created_at')
        
        if status_filter:
            queryset = queryset.filter(status__iexact=status_filter)

        page = self.paginate_queryset(queryset, request, view=self)
        if page is not None:
            serializer = RestaurantOrderSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        
        serializer = RestaurantOrderSerializer(queryset, many=True)
        return self.send_response(data=serializer.data)
    
 
class CustomerRestaurantOrderDetailView(BaseAPIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, order_id):
        # Ensure the order belongs to the authenticated customer
        order = get_object_or_404(
            ResturantOrder.objects.prefetch_related('items__food', 'merchant'), 
            order_id=order_id, 
            customer=request.user
        )
        
        # Use a detailed serializer to include items and merchant info
        serializer = RestaurantOrderDetailSerializer(order)
        
        return self.send_response(
            success=True,
            message="Order details retrieved successfully.",
            data=serializer.data
        )
    
class CustomerHotelBookingListView(BaseAPIView, StandardResultsSetPagination):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        status_filter = request.query_params.get('status')
        queryset = HotelBookingOrder.objects.filter(customer=request.user).order_by('-created_at')
        
        if status_filter:
            queryset = queryset.filter(status__iexact=status_filter)

        page = self.paginate_queryset(queryset, request, view=self)
        if page is not None:
            serializer = HotelBookingOrderSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        
        serializer = HotelBookingOrderSerializer(queryset, many=True)
        return self.send_response(data=serializer.data)
    
class CustomerHotelBookingDetailView(BaseAPIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, booking_id):
        # Retrieve the specific booking for the logged-in customer
        # prefetch_related is used for the nested HotelBookingOrderItem set
        booking = get_object_or_404(
            HotelBookingOrder.objects.prefetch_related('booking_items__room_category', 'merchant'),
            booking_id=booking_id,
            customer=request.user
        )
        
        serializer = HotelBookingOrderDetailSerializer(booking)
        
        return self.send_response(
            success=True,
            message="Hotel booking details retrieved successfully.",
            data=serializer.data
        )
    
# class CustomerHotelBookingDetailView(BaseAPIView):
#     permission_classes = [permissions.IsAuthenticated]

#     def get(self, request, booking_id):
#         order = get_object_or_404(HotelBookingOrder, booking_id=booking_id, customer=request.user)
#         serializer = HotelBookingOrderDetailSerializer(order)
#         return self.send_response(data=serializer.data)      
    
class CustomerBusBookingListView(BaseAPIView, StandardResultsSetPagination):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        status_filter = request.query_params.get('status')
        queryset = BusBookingOrder.objects.filter(customer=request.user).order_by('-created_at')
        
        if status_filter:
            queryset = queryset.filter(status__iexact=status_filter)

        page = self.paginate_queryset(queryset, request, view=self)
        if page is not None:
            serializer = BusBookingOrderSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        
        serializer = BusBookingOrderSerializer(queryset, many=True)
        return self.send_response(data=serializer.data)
    
    
    
class CustomerBusBookingDetailView(BaseAPIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, booking_id):
        # Retrieve the specific bus booking for the logged-in user
        # prefetch_related is used to get the specific seats in one query
        booking = get_object_or_404(
            BusBookingOrder.objects.prefetch_related(
                'booking_seats__seat', 
                'trip', 
                'pickup_point', 
                'dropoff_point'
            ),
            booking_id=booking_id,
            customer=request.user
        )
        
        serializer = BusBookingOrderDetailSerializer(booking)
        
        return self.send_response(
            success=True,
            message="Bus booking details retrieved successfully.",
            data=serializer.data
        )


class CustomerRecentActivitiesListView(BaseAPIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        user = request.user
        
        # Query up to 6 recent records for each category to ensure we get enough items for combining
        ecom_orders = list(EcommerceOrder.objects.filter(customer=user).select_related('merchant').order_by('-created_at')[:6])
        rest_orders = list(ResturantOrder.objects.filter(customer=user).select_related('merchant').order_by('-created_at')[:6])
        bus_bookings = list(BusBookingOrder.objects.filter(customer=user).select_related('trip', 'trip__bus', 'trip__merchant').order_by('-created_at')[:6])
        hotel_bookings = list(HotelBookingOrder.objects.filter(customer=user).select_related('merchant').order_by('-created_at')[:6])

        # Combine all queries
        combined = ecom_orders + rest_orders + bus_bookings + hotel_bookings

        # Sort the combined list by 'created_at' descending
        combined.sort(key=lambda x: x.created_at, reverse=True)

        # Slice to return only the last 6 overall
        recent_activities = combined[:6]

        serializer = CustomerRecentActivitySerializer(recent_activities, many=True, context={'request': request})
        return self.send_response(
            success=True,
            message="Recent activities retrieved successfully.",
            data=serializer.data
        )