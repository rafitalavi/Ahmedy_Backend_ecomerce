from django.urls import path
from .views import (
    CategoryListCreateView, 
    CategoryDetailView, 
    FoodListCreateView, 
    FoodDetailView,
    NearbyRestaurantAPIView,
    CategoryToggleActiveView,
    FoodToggleActiveView ,
    MerchantStoreDetailAPIView,
    FoodDetailAPIView,
    CategoryFoodListAPIView,
    FoodReviewAPIView,
    MerchantOrderListView,
    MerchantOrderDetailView,
    MerchantUpdateOrderStatusView,
    RestaurantMerchantDashboardAPIView,
)   
urlpatterns = [
    # Category endpoints
    path('categories/', CategoryListCreateView.as_view(), name='category-list'),
    path('categories/<uuid:pk>/', CategoryDetailView.as_view(), name='category-detail'),
    
    # Food endpoints
    path('items/', FoodListCreateView.as_view(), name='food-list'),
    path('items/<uuid:pk>/', FoodDetailView.as_view(), name='food-detail'),
    
    # Nearby restaurants
    path('nearby-restaurants/', NearbyRestaurantAPIView.as_view(), name='nearby-restaurants'),
    path('restaurant-store/<uuid:merchant_id>/', MerchantStoreDetailAPIView.as_view(), name='merchant-store-detail'),
    path('food-detail/<uuid:food_id>/', FoodDetailAPIView.as_view(), name='food-detail'),
    
    # Toggle active status
    path('categories/<uuid:pk>/toggle-active/', CategoryToggleActiveView.as_view(), name='category-toggle-active'),
    path('items/<uuid:pk>/toggle-active/', FoodToggleActiveView.as_view(), name='food-toggle-active'),
    path('categories/<uuid:category_id>/foods/', CategoryFoodListAPIView.as_view(), name='category-food-list'),
    
    # Food reviews
    path('food/<uuid:food_id>/reviews/', FoodReviewAPIView.as_view(), name='food-reviews'),
    
    
    # Merchant Dashboard
    path('merchant/dashboard/', RestaurantMerchantDashboardAPIView.as_view(), name='restaurant-merchant-dashboard'),
    #order endpoints
    path('merchant/orders/', MerchantOrderListView.as_view(), name='merchant-order-list'),
    
    # Detail and Status Update for a specific order
    path('merchant/orders/<str:order_id>/', MerchantOrderDetailView.as_view(), name='merchant-order-detail'),
    path('merchant/orders/<str:order_id>/update-status/', MerchantUpdateOrderStatusView.as_view(), name='merchant-update-order-status'),
]