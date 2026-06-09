from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status, permissions
from django.shortcuts import get_object_or_404
from django.utils.timezone import localdate
from django.db.models import Sum, Avg
from orders.models import HotelBookingOrder, HotelBookingOrderItem
from .models import RoomCategory, RoomCategoryExtraImage, Room , HotelReview, HotelCheckInCheckoutable
from .serializers import RoomCategorySerializer, RoomSerializer ,HotelDetailSerializer,RoomCategoryDetailSerializer ,HotelReviewSerializer ,HotelListSerializer , MerchantBannerSerializer ,HotelCheckInCheckoutableSerializer
from .utils import BaseAPIView , IsCustomer, IsHotelMerchant
from accounts.models import MerchantProfile , MerchantBanner



class HotelCheckInListCreateView(BaseAPIView):
    permission_classes = [IsHotelMerchant]

    def get(self, request):
        """List policy only for the logged-in merchant."""
        # Filter by the merchant profile of the logged-in user
        checkins = HotelCheckInCheckoutable.objects.filter(
            hotel=request.user.merchant_profile, 
            is_active=True
        )
        serializer = HotelCheckInCheckoutableSerializer(checkins, many=True)
        return self.send_response(
            success=True, 
            message="Hotel policy retrieved.", 
            data=serializer.data
        )

    def post(self, request):
        try:
            merchant_profile = request.user.merchant_profile
        except (AttributeError, MerchantProfile.DoesNotExist):
            return self.send_response(
                success=False,
                message="User is not a Merchant.",
                status_code=status.HTTP_403_FORBIDDEN
            )

        # Check if policy already exists (since it's a OneToOne relationship)
        if HotelCheckInCheckoutable.objects.filter(hotel=merchant_profile).exists():
            return self.send_response(
                success=False,
                message="Policy already exists for this hotel. Use PATCH to update.",
                status_code=status.HTTP_400_BAD_REQUEST
            )

        serializer = HotelCheckInCheckoutableSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save(hotel=merchant_profile)
            return self.send_response(
                success=True, 
                message="Hotel policy created successfully.", 
                data=serializer.data, 
                status_code=status.HTTP_201_CREATED
            )
        return self.send_response(False, "Validation failed.", serializer.errors, status.HTTP_400_BAD_REQUEST)


class HotelCheckInDetailView(BaseAPIView):
    permission_classes = [IsHotelMerchant]

    def get_object(self, pk, user):
        # Secure the lookup: the policy MUST belong to the requesting user's merchant profile
        return get_object_or_404(HotelCheckInCheckoutable, pk=pk, hotel__user=user)

    def get(self, request, pk):
        instance = self.get_object(pk, request.user)
        serializer = HotelCheckInCheckoutableSerializer(instance)
        return self.send_response(data=serializer.data)

    def patch(self, request, pk):
        instance = self.get_object(pk, request.user)
        serializer = HotelCheckInCheckoutableSerializer(instance, data=request.data, partial=True)
        
        if serializer.is_valid():
            serializer.save()
            return self.send_response(message="Updated successfully.", data=serializer.data)
        return self.send_response(False, "Update failed.", serializer.errors, status.HTTP_400_BAD_REQUEST)

    def delete(self, request, pk):
        instance = self.get_object(pk, request.user)
        instance.is_active = False
        instance.save()
        return self.send_response(message="Record deactivated.", status_code=status.HTTP_204_NO_CONTENT)
# ==============================
#  ROOM CATEGORY VIEWS
# ==============================

class RoomCategoryAPIView(BaseAPIView):
    permission_classes = [IsHotelMerchant]

    def get(self, request):
        categories = RoomCategory.objects.filter(merchant=request.user.merchant_profile)
        serializer = RoomCategorySerializer(categories, many=True)
        return self.send_response(message="Categories retrieved successfully", data=serializer.data)

    def post(self, request):
        extra_images = request.FILES.getlist('extra_images') 
        serializer = RoomCategorySerializer(data=request.data)
        
        if serializer.is_valid():
            category = serializer.save(merchant=request.user.merchant_profile)
            for img in extra_images:
                RoomCategoryExtraImage.objects.create(category=category, image=img)
                
            return self.send_response(
                message="Category created successfully",
                data=RoomCategorySerializer(category).data,
                status_code=status.HTTP_201_CREATED
            )
        return self.send_response(False, "Validation error", serializer.errors, status.HTTP_400_BAD_REQUEST)


class RoomCategoryDetailAPIView(BaseAPIView):
    permission_classes = [IsHotelMerchant]

    def get_object(self, pk):
        return get_object_or_404(RoomCategory, id=pk, merchant=self.request.user.merchant_profile)

    def patch(self, request, pk):
        category = self.get_object(pk)
        serializer = RoomCategorySerializer(category, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return self.send_response(message="Category updated successfully", data=serializer.data)
        return self.send_response(False, "Update failed", serializer.errors, status.HTTP_400_BAD_REQUEST)

    def delete(self, request, pk):
        category = self.get_object(pk)
        category.delete()
        return self.send_response(message="Category deleted successfully")


class RoomCategoryToggleView(BaseAPIView):
    permission_classes = [IsHotelMerchant]

    def patch(self, request, pk):
        category = get_object_or_404(RoomCategory, id=pk, merchant=request.user.merchant_profile)
        category.is_active = not category.is_active
        category.save()
        return self.send_response(message="Status toggled", data={"is_active": category.is_active})


# ==============================
#  ROOM VIEWS
# ==============================

class RoomListCreateAPIView(BaseAPIView):
    permission_classes = [IsHotelMerchant]

    def get(self, request):
        # Security: Filter by the current merchant's categories
        rooms = Room.objects.filter(
            category__merchant=request.user.merchant_profile
        ).order_by('-created_at')
        serializer = RoomSerializer(rooms, many=True)
        return self.send_response(message="Rooms retrieved successfully", data=serializer.data)

    def post(self, request):
        serializer = RoomSerializer(data=request.data)
        if serializer.is_valid():
            # You might want to verify the category belongs to the merchant here
            serializer.save()
            return self.send_response(message="Room created successfully", data=serializer.data, status_code=status.HTTP_201_CREATED)
        return self.send_response(False, "Validation error", serializer.errors, status.HTTP_400_BAD_REQUEST)


class RoomDetailAPIView(BaseAPIView):
    permission_classes = [IsHotelMerchant]

    def get_object(self, pk):
        return get_object_or_404(Room, pk=pk, category__merchant=self.request.user.merchant_profile)

    def get(self, request, pk):
        room = self.get_object(pk)
        serializer = RoomSerializer(room)
        return self.send_response(data=serializer.data)

    def patch(self, request, pk):
        room = self.get_object(pk)
        serializer = RoomSerializer(room, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return self.send_response(message="Room updated successfully", data=serializer.data)
        return self.send_response(False, "Update failed", serializer.errors, status.HTTP_400_BAD_REQUEST)

    def delete(self, request, pk):
        room = self.get_object(pk)
        room.delete()
        return self.send_response(message="Room deleted successfully")
    
class RoomCategoryWithRoomsAPIView(BaseAPIView):
    permission_classes = [IsHotelMerchant]

    def get(self, request, category_id):
        # 1. Fetch category, ensuring it belongs to this merchant
        category = get_object_or_404(
            RoomCategory, 
            id=category_id, 
            merchant=request.user.merchant_profile
        )
        
        # 2. Serialize the data
        serializer = RoomCategoryDetailSerializer(category)
        
        # 3. Return custom response
        return self.send_response(
            success=True,
            message="Category and room list retrieved successfully",
            data=serializer.data
        )
        
        

class HotelHomeScreenAPIView(BaseAPIView):
    """
    API for the Hotel Home Screen (UI: Search, Banners, and Hotel List)
    """
    permission_classes = [permissions.AllowAny] # Home screen is usually public

    def get(self, request):
        # 1. Get Hotels only
        queryset = MerchantProfile.objects.filter(merchant_type='HOTEL')

        # 2. Handle Search by City (UI: "Search by City" box)
        city_query = request.query_params.get('city', None)
        if city_query:
            queryset = queryset.filter(city__icontains=city_query)

        # 3. Serialize Hotel List
        serializer = HotelListSerializer(queryset, many=True)

        # 4. Optional: Get Global Hotel Banners (for the Top Slider)
        # Here we pick banners from all active hotel merchants
        global_banners = MerchantBanner.objects.filter(
            merchant__merchant_type='HOTEL'
        ).order_by('-created_at')[:5]
        banner_serializer = MerchantBannerSerializer(global_banners, many=True)

        custom_data = {
            "top_banners": banner_serializer.data, # For the "HAPPY PARTY" slider area
            "hotels": serializer.data             # For the "List of Hotels" grid
        }

        return self.send_response(
            message="Hotel home data retrieved",
            data=custom_data
        )


class HotelDetailAPIView(BaseAPIView):
    """
    API to fetch details for a single hotel, including its room categories.
    """
    permission_classes = [permissions.AllowAny]

    def get(self, request, pk):
        # Fetch the specific merchant/hotel
        hotel = get_object_or_404(MerchantProfile, id=pk, merchant_type='HOTEL')
        
        # Serialize using the HotelDetailSerializer (which includes room_categories)
        serializer = HotelDetailSerializer(hotel)
        
        return self.send_response(
            message="Hotel details retrieved successfully",
            data=serializer.data
        )


class HotelReviewListCreateAPIView(BaseAPIView):
    # GET is public, POST is restricted to Customers
    def get_permissions(self):
        if self.request.method == 'POST':
            return [IsCustomer()]
        return [permissions.AllowAny()]

    def get(self, request, merchant_id):
        """List reviews for a specific merchant."""
        reviews = HotelReview.objects.filter(marchent_id=merchant_id).order_by('-created_at')
        serializer = HotelReviewSerializer(reviews, many=True)
        return self.send_response(message="Reviews retrieved", data=serializer.data)

    def post(self, request, merchant_id):
        """Create a new review."""
        merchant = get_object_or_404(MerchantProfile, id=merchant_id)
        
        # Check if customer already reviewed this hotel
        if HotelReview.objects.filter(user=request.user, marchent=merchant).exists():
            return self.send_response(False, "You have already reviewed this hotel", None, status.HTTP_400_BAD_REQUEST)

        serializer = HotelReviewSerializer(data=request.data)
        if serializer.is_valid():
            # Rating validation
            if not (1 <= serializer.validated_data['rating'] <= 5):
                return self.send_response(False, "Rating must be between 1 and 5", None, status.HTTP_400_BAD_REQUEST)
                
            serializer.save(user=request.user, marchent=merchant)
            return self.send_response(True, "Review posted successfully", serializer.data, status.HTTP_201_CREATED)
        
        return self.send_response(False, "Validation error", serializer.errors, status.HTTP_400_BAD_REQUEST)

class HotelReviewDetailAPIView(BaseAPIView):
    permission_classes = [IsCustomer]

    def get_object(self, pk, user):
        return get_object_or_404(HotelReview, pk=pk, user=user)

    def patch(self, request, pk):
        """Edit a review (Customer only)."""
        review = self.get_object(pk, request.user)
        serializer = HotelReviewSerializer(review, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return self.send_response(message="Review updated", data=serializer.data)
        return self.send_response(False, "Update failed", serializer.errors, status.HTTP_400_BAD_REQUEST)

    def delete(self, request, pk):
        """Delete a review (Customer only)."""
        review = self.get_object(pk, request.user)
        review.delete()
        return self.send_response(message="Review deleted successfully")


# ==========================================
#  HOTEL MERCHANT VIEWS (DASHBOARD & MANAGEMENT)
# ==========================================

class HotelMerchantDashboardAPIView(BaseAPIView):
    permission_classes = [IsHotelMerchant]

    def get(self, request):
        merchant_profile = request.user.merchant_profile
        today = localdate()

        # 1. Booked: Count of CONFIRMED / PENDING bookings that end today or later
        booked_count = HotelBookingOrder.objects.filter(
            merchant=merchant_profile,
            status__in=['CONFIRMED', 'PENDING'],
            check_out_date__gte=today
        ).count()

        # 2. Current Guests: Total number of guests currently checked in
        current_guests = HotelBookingOrder.objects.filter(
            merchant=merchant_profile,
            status='CONFIRMED',
            check_in_date__lte=today,
            check_out_date__gte=today
        ).aggregate(total_guests=Sum('number_of_guests'))['total_guests'] or 0

        # 3. Available Room: Total rooms minus occupied rooms today
        total_rooms = Room.objects.filter(category__merchant=merchant_profile, is_active=True).count()
        occupied_rooms = HotelBookingOrderItem.objects.filter(
            booking__merchant=merchant_profile,
            booking__status='CONFIRMED',
            booking__check_in_date__lte=today,
            booking__check_out_date__gte=today
        ).aggregate(total_occupied=Sum('quantity'))['total_occupied'] or 0
        available_rooms = max(0, total_rooms - occupied_rooms)

        # 4. Revenue Today: Sum of total_amount of bookings paid today
        revenue_today = HotelBookingOrder.objects.filter(
            merchant=merchant_profile,
            is_paid=True,
            paid_at__date=today
        ).aggregate(total_rev=Sum('total_amount'))['total_rev'] or 0.0

        # 5. Average Rating
        avg_rating = merchant_profile.hotel_reviews.aggregate(Avg('rating'))['rating__avg']
        avg_rating = round(avg_rating, 1) if avg_rating else 0.0

        # 6. Recent Bookings: Last 10 bookings
        recent_bookings = HotelBookingOrder.objects.filter(
            merchant=merchant_profile
        ).order_by('-created_at')[:10]

        bookings_data = []
        for b in recent_bookings:
            first_item = b.booking_items.first()
            room_name = "N/A"
            room_number = "N/A"
            if first_item:
                room_name = first_item.room_category.name
                if first_item.assigned_room:
                    room_number = first_item.assigned_room.room_number_or_name

            bookings_data.append({
                "booking_id": b.booking_id,
                "guest_name": b.guest_name or f"{b.customer.first_name} {b.customer.last_name}".strip(),
                "guest_phone": b.guest_phone or b.customer.phone_number,
                "guest_email": b.guest_email or b.customer.email,
                "number_of_guests": b.number_of_guests,
                "room_category_name": room_name,
                "room_number": room_number,
                "check_in_date": b.check_in_date,
                "check_out_date": b.check_out_date,
                "total_amount": b.total_amount,
                "status": b.status,
                "is_paid": b.is_paid,
                "created_at": b.created_at
            })

        data = {
            "hotel_name": merchant_profile.shop_name,
            "logo": request.build_absolute_uri(merchant_profile.logo.url) if merchant_profile.logo else None,
            "average_rating": avg_rating,
            "stats": {
                "booked": booked_count,
                "current_guests": current_guests,
                "available_rooms": available_rooms,
                "revenue_today": float(revenue_today)
            },
            "recent_bookings": bookings_data
        }

        return self.send_response(
            success=True,
            message="Dashboard data retrieved successfully.",
            data=data
        )


class HotelMerchantBookingListAPIView(BaseAPIView):
    permission_classes = [IsHotelMerchant]

    def get(self, request):
        merchant_profile = request.user.merchant_profile
        queryset = HotelBookingOrder.objects.filter(merchant=merchant_profile)

        # Filters
        status_filter = request.query_params.get('status')
        if status_filter:
            queryset = queryset.filter(status=status_filter)

        is_paid_filter = request.query_params.get('is_paid')
        if is_paid_filter is not None:
            is_paid_bool = is_paid_filter.lower() in ['true', '1']
            queryset = queryset.filter(is_paid=is_paid_bool)

        check_in_start = request.query_params.get('check_in_start')
        if check_in_start:
            queryset = queryset.filter(check_in_date__gte=check_in_start)

        check_in_end = request.query_params.get('check_in_end')
        if check_in_end:
            queryset = queryset.filter(check_in_date__lte=check_in_end)

        queryset = queryset.order_by('-created_at')

        bookings_data = []
        for b in queryset:
            first_item = b.booking_items.first()
            room_name = "N/A"
            room_number = "N/A"
            if first_item:
                room_name = first_item.room_category.name
                if first_item.assigned_room:
                    room_number = first_item.assigned_room.room_number_or_name

            bookings_data.append({
                "booking_id": b.booking_id,
                "guest_name": b.guest_name or f"{b.customer.first_name} {b.customer.last_name}".strip(),
                "guest_phone": b.guest_phone or b.customer.phone_number,
                "guest_email": b.guest_email or b.customer.email,
                "number_of_guests": b.number_of_guests,
                "room_category_name": room_name,
                "room_number": room_number,
                "check_in_date": b.check_in_date,
                "check_out_date": b.check_out_date,
                "total_amount": b.total_amount,
                "status": b.status,
                "is_paid": b.is_paid,
                "created_at": b.created_at
            })

        return self.send_response(
            success=True,
            message="Merchant bookings retrieved successfully.",
            data=bookings_data
        )


class HotelMerchantBookingDetailAPIView(BaseAPIView):
    permission_classes = [IsHotelMerchant]

    def get(self, request, booking_id):
        merchant_profile = request.user.merchant_profile
        booking = get_object_or_404(HotelBookingOrder, booking_id=booking_id, merchant=merchant_profile)

        items_data = []
        for item in booking.booking_items.all():
            items_data.append({
                "id": item.id,
                "room_category": {
                    "id": item.room_category.id,
                    "name": item.room_category.name,
                    "cost_per_day": item.room_category.cost_per_day
                },
                "assigned_room": {
                    "id": item.assigned_room.id,
                    "room_number_or_name": item.assigned_room.room_number_or_name
                } if item.assigned_room else None,
                "quantity": item.quantity,
                "nightly_rate": item.nightly_rate,
                "number_of_nights": item.number_of_nights,
                "subtotal": item.subtotal
            })

        data = {
            "booking_id": booking.booking_id,
            "guest_name": booking.guest_name or f"{booking.customer.first_name} {booking.customer.last_name}".strip(),
            "guest_phone": booking.guest_phone or booking.customer.phone_number,
            "guest_email": booking.guest_email or booking.customer.email,
            "special_requests": booking.special_requests,
            "number_of_guests": booking.number_of_guests,
            "check_in_date": booking.check_in_date,
            "check_out_date": booking.check_out_date,
            "number_of_nights": booking.number_of_nights,
            "subtotal": booking.subtotal,
            "total_amount": booking.total_amount,
            "status": booking.status,
            "is_paid": booking.is_paid,
            "paid_at": booking.paid_at,
            "created_at": booking.created_at,
            "booking_items": items_data
        }

        return self.send_response(
            success=True,
            message="Booking details retrieved successfully.",
            data=data
        )


class HotelMerchantBookingStatusUpdateAPIView(BaseAPIView):
    permission_classes = [IsHotelMerchant]

    def patch(self, request, booking_id):
        merchant_profile = request.user.merchant_profile
        booking = get_object_or_404(HotelBookingOrder, booking_id=booking_id, merchant=merchant_profile)

        new_status = request.data.get('status')
        if not new_status:
            return self.send_response(
                success=False,
                message="status is required.",
                status_code=status.HTTP_400_BAD_REQUEST
            )

        if new_status not in HotelBookingOrder.BookingStatus.values:
            return self.send_response(
                success=False,
                message=f"Invalid status. Must be one of {HotelBookingOrder.BookingStatus.values}.",
                status_code=status.HTTP_400_BAD_REQUEST
            )

        booking.status = new_status
        booking.save()

        return self.send_response(
            success=True,
            message=f"Booking status updated to {new_status} successfully.",
            data={"booking_id": booking.booking_id, "status": booking.status}
        )


class HotelMerchantAssignRoomAPIView(BaseAPIView):
    permission_classes = [IsHotelMerchant]

    def post(self, request, booking_id):
        merchant_profile = request.user.merchant_profile
        booking = get_object_or_404(HotelBookingOrder, booking_id=booking_id, merchant=merchant_profile)
        
        booking_item_id = request.data.get('booking_item_id')
        room_id = request.data.get('room_id')

        if not booking_item_id or not room_id:
            return self.send_response(
                success=False,
                message="booking_item_id and room_id are required.",
                status_code=status.HTTP_400_BAD_REQUEST
            )

        booking_item = get_object_or_404(HotelBookingOrderItem, id=booking_item_id, booking=booking)
        room = get_object_or_404(Room, id=room_id, category=booking_item.room_category)

        booking_item.assigned_room = room
        booking_item.save()

        return self.send_response(
            success=True,
            message="Room assigned successfully.",
            data={
                "booking_id": booking.booking_id,
                "booking_item_id": booking_item.id,
                "assigned_room_id": room.id,
                "room_number_or_name": room.room_number_or_name
            }
        )