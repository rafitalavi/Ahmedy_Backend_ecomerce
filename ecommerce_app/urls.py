from django.urls import path
from .views import (CategoryViewSet,  EcommerceOrderStatusUpdateView , ProductStepOneAPIView ,ProductDetailAPIView , ProductVariantCreateAPIView ,ProductReviewEditAPIView,ProductFullDetailAPIView , ProductEditAPIView , ProductVariantDeleteAPIView , ProductDeleteAPIView , ProductReviewCreateAPIView , ProductReviewsListAPIView,ProductToggleActiveAPIView,
                    ProductlistForCustomerAPIView, ProductDetailForCustomerAPIView , MerchantProductListAPIView) 

urlpatterns = [
    path('categories/', CategoryViewSet.as_view(), name='category-list'),
    path('products/create/', ProductStepOneAPIView.as_view(), name='product-step-one'),
    path('products/<int:product_id>/toggle-active/', ProductToggleActiveAPIView.as_view(), name='product-toggle-active'),

    path('products/merchant/list/', MerchantProductListAPIView.as_view(), name='product-merchant-list'), 
    path('products/<int:product_id>/', ProductDetailAPIView.as_view(), name='product-detail'),
    path('products/<int:product_id>/full/', ProductFullDetailAPIView.as_view(), name='product-full-detail'),
    path('products/<int:product_id>/variants/', ProductVariantCreateAPIView.as_view(), name='product-variant-create'),
    path('products/<int:product_id>/edit/', ProductEditAPIView.as_view(), name='product-edit'),
    path('variants/<int:variant_id>/delete/', ProductVariantDeleteAPIView.as_view(), name='product-variant-delete'),
    path('products/<int:product_id>/delete/', ProductDeleteAPIView.as_view(), name='product-delete'),
    path('products/<int:product_id>/reviews/', ProductReviewCreateAPIView.as_view(), name='product-review-create'),
    path('products/<int:product_id>/reviews/list/', ProductReviewsListAPIView.as_view(), name='product-reviews-list'),
    path('reviews/<int:review_id>/edit/', ProductReviewEditAPIView.as_view(), name='product-review-edit'),
    path('products/customer/', ProductlistForCustomerAPIView.as_view(), name='product-list-customer'),
    path('products/customer/<int:product_id>/', ProductDetailForCustomerAPIView.as_view(), name='product-detail-customer'),
    path('delivery/pickup/<str:order_id>/', EcommerceOrderStatusUpdateView.as_view(), name='task-pickup'),
    
]
 