from django.shortcuts import render
from .models import FoodCategory, Food, FoodExtraImage , FoodReview
from .serializers import FoodCategorySerializer, FoodSerializer, FoodExtraImageSerializer, MerchantProfileSerializer, MerchantBannerSerializer, CategorySerializer, FoodSerializer , CategoryWithFoodSerializer , FoodReviewSerializer, CreateReviewSerializer 
# Create your views here.
from rest_framework.views import APIView
from django.shortcuts import get_object_or_404
from rest_framework.permissions import IsAuthenticated
from .utils import CustomResponseMixin, IsRestaurantMerchant
from rest_framework import status
from accounts.models import MerchantProfile

from rest_framework.permissions import IsAuthenticatedOrReadOnly
from django.shortcuts import get_object_or_404

class CategoryListCreateView(APIView, CustomResponseMixin):
    permission_classes = [IsAuthenticated, IsRestaurantMerchant]

    def get(self, request):
        try:
            # Safely access the profile
            merchant_profile = request.user.merchant_profile
            categories = FoodCategory.objects.filter(merchant=merchant_profile)
            serializer = FoodCategorySerializer(categories, many=True)
            return self.success_response(serializer.data, "Categories retrieved.")
            
        except MerchantProfile.DoesNotExist:
            return self.unauthorized_response("Merchant profile not found for this user.")

    def post(self, request):
        try:
            merchant_profile = request.user.merchant_profile
            serializer = FoodCategorySerializer(data=request.data)
            if serializer.is_valid():
                serializer.save(merchant=merchant_profile)
                return self.success_response(serializer.data, "Category created.", status.HTTP_201_CREATED)
            return self.error_response(serializer.errors, "Validation Error.")
            
        except MerchantProfile.DoesNotExist:
            return self.unauthorized_response("Only accounts with a Merchant Profile can create categories.")


    
class CategoryDetailView(APIView, CustomResponseMixin):
    permission_classes = [IsAuthenticated, IsRestaurantMerchant]
    def get(self, request, pk):
        category = get_object_or_404(FoodCategory, id=pk, merchant=request.user.merchant_profile)
        serializer = FoodCategorySerializer(category)
        return self.success_response(serializer.data, "Category details.")

    def patch(self, request, pk):
        category = get_object_or_404(FoodCategory, id=pk, merchant=request.user.merchant_profile)
        # partial=True is the key here for PATCH
        serializer = FoodCategorySerializer(category, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return self.success_response(serializer.data, "Category partially updated.")
        return self.error_response(serializer.errors, "Patch update failed.")


    def delete(self, request, pk):
        category = get_object_or_404(FoodCategory, id=pk, merchant=request.user.merchant_profile)
        category.delete()
        return self.success_response(None, "Category deleted.", status.HTTP_204_NO_CONTENT)
    
    
    
    
class FoodListCreateView(APIView, CustomResponseMixin):
    permission_classes = [IsAuthenticated, IsRestaurantMerchant]

    def get(self, request):
        # Optional category filtering: /items/?category_id=<uuid>
        cat_id = request.query_params.get('category_id')
        foods = Food.objects.filter(merchant=request.user.merchant_profile)
        if cat_id:
            foods = foods.filter(category_id=cat_id)
        
        serializer = FoodSerializer(foods, many=True)
        return self.success_response(serializer.data, "Food items retrieved.")

    def post(self, request):
        serializer = FoodSerializer(data=request.data)
        if serializer.is_valid():
            # Save the primary food object
            food = serializer.save(merchant=request.user.merchant_profile)
            
            # Handle multiple extra images from the UI 'Extras' slots
            extra_files = request.FILES.getlist('extras')
            for f in extra_files:
                FoodExtraImage.objects.create(food=food, image=f)
                
            return self.success_response(serializer.data, "Food item created.", status.HTTP_201_CREATED)
        return self.error_response(serializer.errors, "Failed to create food.")

class FoodDetailView(APIView, CustomResponseMixin):
    permission_classes = [IsAuthenticated, IsRestaurantMerchant]

    def get(self, request, pk):
        food = get_object_or_404(Food, id=pk, merchant=request.user.merchant_profile)
        serializer = FoodSerializer(food)
        return self.success_response(serializer.data, "Food item details.")

    def patch(self, request, pk):
        food = get_object_or_404(Food, id=pk, merchant=request.user.merchant_profile)
        serializer = FoodSerializer(food, data=request.data, partial=True)
        
        if serializer.is_valid():
            serializer.save()
            
            # Optional: Handle extra images if sent during patch
            if 'extras' in request.FILES:
                extra_files = request.FILES.getlist('extras')
                for f in extra_files:
                    FoodExtraImage.objects.create(food=food, image=f)
            
            return self.success_response(serializer.data, "Food item partially updated.")
        return self.error_response(serializer.errors, "Patch update failed.")

    def delete(self, request, pk):
        food = get_object_or_404(Food, id=pk, merchant=request.user.merchant_profile)
        food.delete()
        return self.success_response(None, "Food item deleted.", status.HTTP_204_NO_CONTENT)
    
    
class CategoryToggleActiveView(APIView, CustomResponseMixin):
    permission_classes = [IsAuthenticated, IsRestaurantMerchant]

    def post(self, request, pk):
        """Toggle category status: Active <-> Inactive"""
        category = get_object_or_404(FoodCategory, id=pk, merchant=request.user.merchant_profile)
        
        category.is_active = not category.is_active
        category.save()
        
        status_text = "activated" if category.is_active else "deactivated"
        serializer = FoodCategorySerializer(category)
        
        return self.success_response(
            serializer.data, 
            f"Category successfully {status_text}."
        )
        
class FoodToggleActiveView(APIView, CustomResponseMixin):
    permission_classes = [IsAuthenticated, IsRestaurantMerchant]

    def post(self, request, pk):
        """Toggle food item status: Active <-> Inactive"""
        food = get_object_or_404(Food, id=pk, merchant=request.user.merchant_profile)
        
        food.is_active = not food.is_active
        food.save()
        
        status_text = "activated" if food.is_active else "deactivated"
        serializer = FoodSerializer(food)
        
        return self.success_response(
            serializer.data, 
            f"Food item successfully {status_text}."
        )
        
        
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .serializers import MerchantProfileSerializer# Assume you have this
from .utils import get_nearby_merchants

class NearbyRestaurantAPIView(APIView):
    def get(self, request):
        try:
            # 1. Get coordinates from query params
            lat = request.query_params.get('lat')
            lng = request.query_params.get('lng')
            
            if not lat or not lng:
                return Response(
                    {"error": "Please provide lat and lng parameters."},
                    status=status.HTTP_400_BAD_REQUEST
                )

            # 2. Call the utility function
            # We convert to float because query_params are strings
            nearby_restaurants = get_nearby_merchants(
                latitude=float(lat),
                longitude=float(lng),
                radius_km=1.0
            )

            # 3. Serialize and return
            serializer = MerchantProfileSerializer(nearby_restaurants, many=True)
            return Response(serializer.data, status=status.HTTP_200_OK)

        except ValueError:
            return Response(
                {"error": "Invalid coordinate format."},
                status=status.HTTP_400_BAD_REQUEST
            )
        except Exception as e:
            return Response(
                {"error": str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
        
from rest_framework.permissions import AllowAny

class MerchantStoreDetailAPIView(APIView):
    # This is the key! It overrides global settings for this specific view
    authentication_classes = [] 
    permission_classes = [AllowAny]

    def get(self, request, merchant_id):
        try:
            # Use select_related/prefetch_related to make it faster
            merchant = MerchantProfile.objects.prefetch_related('banners', 'food_categories').get(id=merchant_id)
            
            banners = merchant.banners.all()
            categories = merchant.food_categories.filter(is_active=True)

            return Response({
                "merchant_info": {
                    "shop_name": merchant.shop_name,
                    "about": merchant.about,
                    "logo": merchant.logo.url if merchant.logo else None,
                    "opening_time": merchant.opening_time,
                    "closing_time": merchant.closing_time,
                },
                "banners": MerchantBannerSerializer(banners, many=True).data,
                "categories": CategorySerializer(categories, many=True).data
            }, status=status.HTTP_200_OK)
            
        except MerchantProfile.DoesNotExist:
            return Response({"error": "Merchant not found"}, status=status.HTTP_404_NOT_FOUND)
        
class FoodDetailAPIView(APIView):
    """
    Retrieves a single food item by its ID.
    Accessible without a token.
    """
    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request, food_id):
        # get_object_or_404 returns a clean 404 response if the ID is wrong
        food = get_object_or_404(Food.objects.prefetch_related('extra_images'), id=food_id)
        
        # Passing request in context helps the serializer build absolute image URLs
        serializer = FoodSerializer(food, context={'request': request})
        return Response(serializer.data, status=status.HTTP_200_OK)
    
class CategoryFoodListAPIView(APIView):
    """
    Returns a single category and all food items belonging to it.
    """
    authentication_classes = []
    permission_classes = [AllowAny]

    def get(self, request, category_id):
        # We use prefetch_related('foods') to optimize the database query
        category = get_object_or_404(
            FoodCategory.objects.prefetch_related('foods'), 
            id=category_id
        )
        
        serializer = CategoryWithFoodSerializer(category, context={'request': request})
        return Response(serializer.data, status=status.HTTP_200_OK)


class FoodReviewAPIView(APIView):
    permission_classes = [IsAuthenticatedOrReadOnly]

    def get(self, request, food_id):
        reviews = FoodReview.objects.filter(food_id=food_id)
        serializer = FoodReviewSerializer(reviews, many=True, context={'request': request})
        return Response(serializer.data)

    def post(self, request, food_id):
        food = get_object_or_404(Food, id=food_id)
        serializer = CreateReviewSerializer(data=request.data)
        if serializer.is_valid():
            try:
                serializer.save(user=request.user, food=food)
                return Response(serializer.data, status=status.HTTP_201_CREATED)
            except Exception:
                return Response({"error": "Already reviewed."}, status=status.HTTP_400_BAD_REQUEST)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    # --- NEW: EDIT METHOD ---
    def patch(self, request, food_id):
        """
        Allows a customer to edit their existing review.
        """
        # 1. Find the review owned by the current user
        review = FoodReview.objects.filter(food_id=food_id, user=request.user).first()

        if not review:
            return Response(
                {"error": "Review not found or you are not the author."}, 
                status=status.HTTP_404_NOT_FOUND
            )

        # 2. Update the review (partial=True allows sending only 'rating' or only 'comment')
        serializer = CreateReviewSerializer(review, data=request.data, partial=True)
        
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_200_OK)
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, food_id):
        review = FoodReview.objects.filter(food_id=food_id, user=request.user).first()
        if not review:
            return Response({"error": "Not found."}, status=status.HTTP_404_NOT_FOUND)
        review.delete()
        return Response({"message": "Deleted."}, status=status.HTTP_204_NO_CONTENT)
    
    
    
    
    
# Oreder Management for owener


