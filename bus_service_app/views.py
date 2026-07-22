from rest_framework import status
from django.shortcuts import get_object_or_404
from django.db.models import Avg, Count, Sum
from datetime import date, timedelta
from django.utils.timezone import localdate
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.parsers import MultiPartParser, FormParser, JSONParser

# Models & Serializers
from .models import Bus, BusMerchantReview, Trip, Seat
from .serializers import (
    BusSerializer, TripSerializer, BusMerchantReviewSerializer, 
    TripListSerializer, TripDetailSerializer
)
from orders.models import BusBookingOrder

# Utils
from .utils import StandardResultsSetPagination, BusMerchantBaseView, BaseAPIView

# --- MERCHANT SECTION ---

class BusManagerAPIView(BusMerchantBaseView):
    """Manage merchant's bus fleet"""
    pagination_class = StandardResultsSetPagination
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get(self, request, pk=None):
        merchant = request.user.merchant_profile
        if pk:
            bus = get_object_or_404(Bus, pk=pk, merchant=merchant)
            serializer = BusSerializer(bus)
            return self.send_response(message="Bus retrieved", data=serializer.data)

        queryset = Bus.objects.filter(merchant=merchant).order_by('-created_at')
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
        if not self._check_merchant_permissions(request):
            return self.permission_denied_response()

        serializer = BusSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save(merchant=request.user.merchant_profile)
            return self.send_response(success=True, message="Bus Added!", data=serializer.data, status_code=status.HTTP_201_CREATED)
        return self.send_response(success=False, message="Validation Failed", data=serializer.errors, status_code=status.HTTP_400_BAD_REQUEST)

    def patch(self, request, pk):
        if not self._check_merchant_permissions(request): return self.permission_denied_response()
        bus = get_object_or_404(Bus, pk=pk, merchant=request.user.merchant_profile)
        serializer = BusSerializer(bus, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return self.send_response(message="Bus updated", data=serializer.data)
        return self.send_response(success=False, data=serializer.errors, status_code=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, pk):
        if not self._check_merchant_permissions(request): return self.permission_denied_response()
        bus = get_object_or_404(Bus, pk=pk, merchant=request.user.merchant_profile)
        bus.delete()
        return self.send_response(message="Bus deleted.")


class BusToggleActiveView(APIView):
    """
    API View to toggle the is_active status of a specific bus.
    """
    def patch(self, request, pk, format=None):
        # 1. Fetch the bus or return a 404 if it doesn't exist
        bus = get_object_or_404(Bus, pk=pk)
        
        # 2. Toggle the boolean value
        bus.is_active = not bus.is_active
        
        # 3. Save only the specific field to optimize database performance
        bus.save(update_fields=['is_active'])
        
        # 4. Return the updated status
        return Response(
            {
                "message": f"Bus {bus.registration_number} status updated successfully.",
                "is_active": bus.is_active
            }, 
            status=status.HTTP_200_OK
        )

class TripManagerAPIView(BusMerchantBaseView):
    """Manage merchant's trips"""
    pagination_class = StandardResultsSetPagination

    def get(self, request, pk=None):
        merchant = request.user.merchant_profile
        if pk:
            trip = get_object_or_404(Trip, pk=pk, merchant=merchant)
            serializer = TripSerializer(trip)
            return self.send_response(message="Trip retrieved", data=serializer.data)
        
        queryset = Trip.objects.filter(merchant=merchant).order_by('-trip_date')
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
        if not self._check_merchant_permissions(request): 
            return self.permission_denied_response()
            
        merchant = request.user.merchant_profile
        bus_id = request.data.get('bus')

        # Check if the bus exists, belongs to the merchant, AND is active
        bus = Bus.objects.filter(id=bus_id, merchant=merchant).first()
        
        if not bus:
            return self.send_response(
                success=False, 
                message="Bus not found or unauthorized.", 
                status_code=status.HTTP_404_NOT_FOUND
            )

        if not bus.is_active:
            return self.send_response(
                success=False, 
                message="Cannot create trip: This bus is currently inactive.", 
                status_code=status.HTTP_400_BAD_REQUEST
            )

        serializer = TripSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save(merchant=merchant)
            return self.send_response(
                success=True, 
                message="Trip Created!", 
                data=serializer.data, 
                status_code=status.HTTP_201_CREATED
            )
            
        return self.send_response(
            success=False, 
            data=serializer.errors, 
            status_code=status.HTTP_400_BAD_REQUEST
        )

    def patch(self, request, pk):
        if not self._check_merchant_permissions(request): 
            return self.permission_denied_response()
            
        merchant = request.user.merchant_profile
        trip = get_object_or_404(Trip, pk=pk, merchant=merchant)

        if trip.status == 'COMPLETED':
            return self.send_response(
                success=False,
                message="Cannot edit a completed trip.",
                status_code=status.HTTP_400_BAD_REQUEST
            )

        bus_id = request.data.get('bus')
        if bus_id:
            bus = Bus.objects.filter(id=bus_id, merchant=merchant).first()
            if not bus:
                return self.send_response(
                    success=False, 
                    message="Bus not found or unauthorized.", 
                    status_code=status.HTTP_404_NOT_FOUND
                )

            if not bus.is_active:
                return self.send_response(
                    success=False, 
                    message="Cannot update trip: The selected bus is currently inactive.", 
                    status_code=status.HTTP_400_BAD_REQUEST
                )

        serializer = TripSerializer(trip, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return self.send_response(
                success=True,
                message="Trip updated successfully",
                data=serializer.data
            )
            
        return self.send_response(
            success=False, 
            data=serializer.errors, 
            status_code=status.HTTP_400_BAD_REQUEST
        )

class MerchantReviewManagerAPIView(BusMerchantBaseView):
    """Moderation for merchants"""
    def get(self, request, pk=None):
        merchant = request.user.merchant_profile
        if pk:
            review = get_object_or_404(BusMerchantReview, pk=pk, merchant=merchant)
            serializer = BusMerchantReviewSerializer(review)
            return self.send_response(message="Review retrieved", data=serializer.data)         
        
        queryset = BusMerchantReview.objects.filter(merchant=merchant).order_by('-created_at')
        serializer = BusMerchantReviewSerializer(queryset, many=True)
        return self.send_response(message="Reviews retrieved", data=serializer.data)

    def delete(self, request, pk):
        if not self._check_merchant_permissions(request): return self.permission_denied_response()
        review = get_object_or_404(BusMerchantReview, pk=pk, merchant=request.user.merchant_profile)
        review.delete()
        return self.send_response(message="Review deleted.")


# --- CUSTOMER SECTION ---
class CustomerBusReviewAPIView(BaseAPIView):
    """
    POST: Customer gives a rating to a Merchant.
    PATCH: Customer updates their existing rating.
    """
    def post(self, request):
        # We use the serializer you already have
        serializer = BusMerchantReviewSerializer(data=request.data)
        
        if serializer.is_valid():
            # Check if the customer has already reviewed this merchant
            # This prevents "Review Spamming"
            merchant_id = serializer.validated_data['merchant']
            if BusMerchantReview.objects.filter(customer=request.user, merchant=merchant_id).exists():
                return self.send_response(
                    success=False, 
                    message="You have already reviewed this merchant. Please update your existing review.",
                    status_code=status.HTTP_400_BAD_REQUEST
                )

            # Link the review to the logged-in User (the Customer)
            serializer.save(customer=request.user)
            
            return self.send_response(
                success=True, 
                message="Your review has been posted successfully!", 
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
        """Allows a customer to edit their own review"""
        # Security: Only let the customer edit a review they actually wrote
        review = get_object_or_404(BusMerchantReview, pk=pk, customer=request.user)
        
        serializer = BusMerchantReviewSerializer(review, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return self.send_response(
                message="Review updated successfully!", 
                data=serializer.data
            )
            
        return self.send_response(
            success=False, 
            data=serializer.errors, 
            status_code=status.HTTP_400_BAD_REQUEST
        )

class CustomerReviewListView(BaseAPIView):
    """Public reviews and breakdown for a merchant"""
    def get(self, request, merchant_id):
        reviews = BusMerchantReview.objects.filter(merchant_id=merchant_id).order_by('-created_at')
        stats = reviews.aggregate(avg_rating=Avg('rating'), total_reviews=Count('id'))
        breakdown_query = reviews.values('rating').annotate(count=Count('rating'))
        breakdown = {i: 0 for i in range(1, 6)} 
        for item in breakdown_query: breakdown[item['rating']] = item['count']

        serializer = BusMerchantReviewSerializer(reviews, many=True)
        data = {
            "summary": {
                "average_rating": round(stats['avg_rating'] or 0, 1),
                "total_ratings_count": stats['total_reviews'],
                "rating_breakdown": breakdown 
            },
            "reviews": serializer.data
        }
        return self.send_response(message="Reviews retrieved", data=data)


class CustomerTripDiscoveryAPIView(BaseAPIView):
    """Search and default 'Today' list"""
    def get(self, request):
        queryset = Trip.objects.filter(is_active=True, status='SCHEDULED')
        from_loc = request.query_params.get('from')
        to_loc = request.query_params.get('to')
        search_date = request.query_params.get('date')

        if from_loc or to_loc or search_date:
            if from_loc:
                queryset = queryset.filter(points__name__icontains=from_loc, points__point_type='PICKUP')
            if to_loc:
                queryset = queryset.filter(points__name__icontains=to_loc, points__point_type='DROPOFF')
            if search_date:
                queryset = queryset.filter(trip_date=search_date)
        else:
            filters = {'trip_date': date.today()}
            if request.user.is_authenticated and hasattr(request.user, 'country') and request.user.country:
                filters['merchant__country'] = request.user.country
            queryset = queryset.filter(**filters)
        queryset = queryset.distinct().order_by('trip_date')
        serializer = TripListSerializer(queryset, many=True)
        return self.send_response(
            message="Trips retrieved successfully", 
            data=serializer.data
        )


class CustomerTripDetailAPIView(BaseAPIView):
    """Full trip details for booking screen"""
    def get(self, request, pk):
        trip = get_object_or_404(Trip, pk=pk, is_active=True)
        serializer = TripDetailSerializer(trip)
        return self.send_response(message="Trip details retrieved", data=serializer.data)


# ==========================================
#  BUS MERCHANT VIEWS (DASHBOARD & MANAGEMENT)
# ==========================================

class BusMerchantDashboardAPIView(BusMerchantBaseView):
    def get(self, request):
        merchant_profile = request.user.merchant_profile
        today = localdate()
        yesterday = today - timedelta(days=1)

        # 1. Total Buses
        total_buses = Bus.objects.filter(merchant=merchant_profile, is_active=True).count()

        # 2. Published Trip: All active scheduled/ongoing trips of this merchant
        published_trips = Trip.objects.filter(
            merchant=merchant_profile, 
            is_active=True, 
            status__in=['SCHEDULED', 'ONGOING']
        ).count()

        # 3. Total Revenue
        total_revenue = BusBookingOrder.objects.filter(
            trip__merchant=merchant_profile,
            is_paid=True
        ).aggregate(total_rev=Sum('total_amount'))['total_rev'] or 0.0

        # Calculate revenue growth today vs yesterday
        revenue_today = BusBookingOrder.objects.filter(
            trip__merchant=merchant_profile,
            is_paid=True,
            created_at__date=today
        ).aggregate(total_rev=Sum('total_amount'))['total_rev'] or 0.0

        revenue_yesterday = BusBookingOrder.objects.filter(
            trip__merchant=merchant_profile,
            is_paid=True,
            created_at__date=yesterday
        ).aggregate(total_rev=Sum('total_amount'))['total_rev'] or 0.0

        if revenue_yesterday > 0:
            growth_pct = round(((revenue_today - revenue_yesterday) / revenue_yesterday) * 100, 1)
        else:
            growth_pct = 0.0

        # 4. Average Rating
        avg_rating = merchant_profile.bus_reviews.aggregate(Avg('rating'))['rating__avg']
        avg_rating = round(avg_rating, 1) if avg_rating else 0.0

        # 5. Recent Bookings/Ticket Reservations
        recent_bookings = BusBookingOrder.objects.filter(
            trip__merchant=merchant_profile
        ).order_by('-created_at')[:10]

        bookings_data = []
        for b in recent_bookings:
            bookings_data.append({
                "booking_id": b.booking_id,
                "passenger_name": b.passenger_name,
                "passenger_phone": b.passenger_phone,
                "trip_name": b.trip.trip_name if b.trip else None,
                "trip_date": b.trip.trip_date if b.trip else None,
                "seat_count": b.seat_count,
                "total_amount": float(b.total_amount),
                "status": b.status,
                "is_paid": b.is_paid,
                "created_at": b.created_at,
                "seats": [bs.seat.seat_number for bs in b.booking_seats.all()]
            })

        data = {
            "merchant_name": merchant_profile.shop_name,
            "logo": request.build_absolute_uri(merchant_profile.logo.url) if merchant_profile.logo else None,
            "average_rating": avg_rating,
            "stats": {
                "total_buses": total_buses,
                "published_trips": published_trips,
                "total_revenue": float(total_revenue),
                "revenue_today": float(revenue_today),
                "revenue_growth_percentage": growth_pct
            },
            "recent_bookings": bookings_data
        }

        return self.send_response(
            success=True,
            message="Bus dashboard data retrieved successfully.",
            data=data
        )


class BusMerchantBookingListAPIView(BusMerchantBaseView):
    def get(self, request):
        merchant_profile = request.user.merchant_profile
        queryset = BusBookingOrder.objects.filter(trip__merchant=merchant_profile)

        # Filters
        status_filter = request.query_params.get('status')
        if status_filter:
            queryset = queryset.filter(status=status_filter)

        is_paid_filter = request.query_params.get('is_paid')
        if is_paid_filter is not None:
            is_paid_bool = is_paid_filter.lower() in ['true', '1']
            queryset = queryset.filter(is_paid=is_paid_bool)

        trip_id = request.query_params.get('trip_id')
        if trip_id:
            queryset = queryset.filter(trip_id=trip_id)

        queryset = queryset.order_by('-created_at')

        bookings_data = []
        for b in queryset:
            bookings_data.append({
                "booking_id": b.booking_id,
                "passenger_name": b.passenger_name,
                "passenger_phone": b.passenger_phone,
                "trip_name": b.trip.trip_name if b.trip else None,
                "trip_date": b.trip.trip_date if b.trip else None,
                "seat_count": b.seat_count,
                "total_amount": float(b.total_amount),
                "status": b.status,
                "is_paid": b.is_paid,
                "created_at": b.created_at,
                "seats": [bs.seat.seat_number for bs in b.booking_seats.all()]
            })

        return self.send_response(
            success=True,
            message="Merchant bookings retrieved successfully.",
            data=bookings_data
        )


class BusMerchantBookingDetailAPIView(BusMerchantBaseView):
    def get(self, request, booking_id):
        merchant_profile = request.user.merchant_profile
        booking = get_object_or_404(BusBookingOrder, booking_id=booking_id, trip__merchant=merchant_profile)

        data = {
            "booking_id": booking.booking_id,
            "passenger_name": booking.passenger_name,
            "passenger_phone": booking.passenger_phone,
            "seat_count": booking.seat_count,
            "amount_per_seat": float(booking.amount_per_seat),
            "total_amount": float(booking.total_amount),
            "status": booking.status,
            "is_paid": booking.is_paid,
            "created_at": booking.created_at,
            "updated_at": booking.updated_at,
            "pickup_point": {
                "id": booking.pickup_point.id,
                "name": booking.pickup_point.name,
                "time": str(booking.pickup_point.time)
            } if booking.pickup_point else None,
            "dropoff_point": {
                "id": booking.dropoff_point.id,
                "name": booking.dropoff_point.name,
                "time": str(booking.dropoff_point.time)
            } if booking.dropoff_point else None,
            "trip": {
                "id": booking.trip.id if booking.trip else None,
                "trip_name": booking.trip.trip_name if booking.trip else None,
                "trip_date": str(booking.trip.trip_date) if booking.trip else None,
                "bus_registration": booking.trip.bus.registration_number if booking.trip and booking.trip.bus else None
            },
            "seats": [bs.seat.seat_number for bs in booking.booking_seats.all()]
        }

        return self.send_response(
            success=True,
            message="Booking details retrieved successfully.",
            data=data
        )


class BusMerchantBookingStatusUpdateAPIView(BusMerchantBaseView):
    def patch(self, request, booking_id):
        merchant_profile = request.user.merchant_profile
        booking = get_object_or_404(BusBookingOrder, booking_id=booking_id, trip__merchant=merchant_profile)

        new_status = request.data.get('status')
        if not new_status:
            return self.send_response(
                success=False,
                message="status is required.",
                status_code=status.HTTP_400_BAD_REQUEST
            )

        if new_status not in BusBookingOrder.BookingStatus.values:
            return self.send_response(
                success=False,
                message=f"Invalid status. Must be one of {BusBookingOrder.BookingStatus.values}.",
                status_code=status.HTTP_400_BAD_REQUEST
            )

        booking.status = new_status
        booking.save()

        return self.send_response(
            success=True,
            message=f"Booking status updated to {new_status} successfully.",
            data={"booking_id": booking.booking_id, "status": booking.status}
        )