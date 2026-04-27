from rest_framework import status
from django.shortcuts import get_object_or_404
from django.db.models import Avg, Count
from datetime import date

# Models & Serializers
from .models import Bus, BusMerchantReview, Trip
from .serializers import (
    BusSerializer, TripSerializer, BusMerchantReviewSerializer, 
    TripListSerializer, TripDetailSerializer
)

# Utils
from .utils import StandardResultsSetPagination, BusMerchantBaseView, BaseAPIView

# --- MERCHANT SECTION ---

class BusManagerAPIView(BusMerchantBaseView):
    """Manage merchant's bus fleet"""
    pagination_class = StandardResultsSetPagination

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
        if not self.check_permissions(request):
            return self.permission_denied_response()

        serializer = BusSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save(merchant=request.user.merchant_profile)
            return self.send_response(success=True, message="Bus Added!", data=serializer.data, status_code=status.HTTP_201_CREATED)
        return self.send_response(success=False, message="Validation Failed", data=serializer.errors, status_code=status.HTTP_400_BAD_REQUEST)

    def patch(self, request, pk):
        if not self.check_permissions(request): return self.permission_denied_response()
        bus = get_object_or_404(Bus, pk=pk, merchant=request.user.merchant_profile)
        serializer = BusSerializer(bus, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return self.send_response(message="Bus updated", data=serializer.data)
        return self.send_response(success=False, data=serializer.errors, status_code=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, pk):
        if not self.check_permissions(request): return self.permission_denied_response()
        bus = get_object_or_404(Bus, pk=pk, merchant=request.user.merchant_profile)
        bus.delete()
        return self.send_response(message="Bus deleted.")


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
        if not self.check_permissions(request): return self.permission_denied_response()
        merchant = request.user.merchant_profile
        bus_id = request.data.get('bus')

        if not Bus.objects.filter(id=bus_id, merchant=merchant).exists():
            return self.send_response(success=False, message="Unauthorized Bus.", status_code=status.HTTP_403_FORBIDDEN)

        serializer = TripSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save(merchant=merchant)
            return self.send_response(success=True, message="Trip Created!", data=serializer.data, status_code=status.HTTP_201_CREATED)
        return self.send_response(success=False, data=serializer.errors, status_code=status.HTTP_400_BAD_REQUEST)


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
        if not self.check_permissions(request): return self.permission_denied_response()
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