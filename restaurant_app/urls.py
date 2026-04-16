from django.urls import path
from .views import (
    CategoryListCreateView, 
    CategoryDetailView, 
    FoodListCreateView, 
    FoodDetailView
)   
urlpatterns = [
    # Category endpoints
    path('categories/', CategoryListCreateView.as_view(), name='category-list'),
    path('categories/<uuid:pk>/', CategoryDetailView.as_view(), name='category-detail'),
    
    # Food endpoints
    path('items/', FoodListCreateView.as_view(), name='food-list'),
    path('items/<uuid:pk>/', FoodDetailView.as_view(), name='food-detail'),
]