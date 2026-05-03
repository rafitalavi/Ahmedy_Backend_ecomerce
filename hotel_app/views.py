from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status, permissions
from django.shortcuts import get_object_or_404
from .models import RoomCategory, RoomCategoryExtraImage, Room , HotelReview, HotelCheckInCheckoutable
from .serializers import RoomCategorySerializer, RoomSerializer ,HotelDetailSerializer,RoomCategoryDetailSerializer ,HotelReviewSerializer ,HotelListSerializer , MerchantBannerSerializer ,HotelCheckInCheckoutableSerializer
from .utils import BaseAPIView , IsCustomer
from rest_framework.views import APIView
from rest_framework import status, permissions

from .models import HotelReview
from accounts.models import MerchantProfile , MerchantBanner



class HotelCheckInListCreateView(BaseAPIView):
    permission_classes = [permissions.IsAuthenticated]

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
    permission_classes = [permissions.IsAuthenticated]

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
    permission_classes = [permissions.IsAuthenticated]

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
    permission_classes = [permissions.IsAuthenticated]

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
    permission_classes = [permissions.IsAuthenticated]

    def patch(self, request, pk):
        category = get_object_or_404(RoomCategory, id=pk, merchant=request.user.merchant_profile)
        category.is_active = not category.is_active
        category.save()
        return self.send_response(message="Status toggled", data={"is_active": category.is_active})


# ==============================
#  ROOM VIEWS
# ==============================

class RoomListCreateAPIView(BaseAPIView):
    permission_classes = [permissions.IsAuthenticated]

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
    permission_classes = [permissions.IsAuthenticated]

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
    permission_classes = [permissions.IsAuthenticated]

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