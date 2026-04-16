from django.shortcuts import render
from .models import FoodCategory, Food, FoodExtraImage
from .serialers import FoodCategorySerializer, FoodSerializer, FoodExtraImageSerializer
# Create your views here.
from rest_framework.views import APIView
from django.shortcuts import get_object_or_404
from rest_framework.permissions import IsAuthenticated
from .utils import CustomResponseMixin, IsRestaurantMerchant
from rest_framework import status
from accounts.models import MerchantProfile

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
        
        
