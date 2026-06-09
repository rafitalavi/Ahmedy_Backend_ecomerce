from django.urls import path
from .views import (
    RoomCategoryAPIView, RoomCategoryDetailAPIView, RoomCategoryToggleView,
    HotelReviewDetailAPIView, HotelReviewListCreateAPIView, RoomListCreateAPIView,
    HotelDetailAPIView, HotelHomeScreenAPIView, RoomDetailAPIView,
    RoomCategoryWithRoomsAPIView, HotelCheckInListCreateView, HotelCheckInDetailView,
    HotelMerchantDashboardAPIView, HotelMerchantBookingListAPIView,
    HotelMerchantBookingDetailAPIView, HotelMerchantBookingStatusUpdateAPIView,
    HotelMerchantAssignRoomAPIView
)

urlpatterns = [
    # Merchant Management & Dashboard
    path('merchant/dashboard/', HotelMerchantDashboardAPIView.as_view(), name='hotel-merchant-dashboard'),
    path('merchant/bookings/', HotelMerchantBookingListAPIView.as_view(), name='hotel-merchant-booking-list'),
    path('merchant/bookings/<str:booking_id>/', HotelMerchantBookingDetailAPIView.as_view(), name='hotel-merchant-booking-detail'),
    path('merchant/bookings/<str:booking_id>/status/', HotelMerchantBookingStatusUpdateAPIView.as_view(), name='hotel-merchant-booking-status-update'),
    path('merchant/bookings/<str:booking_id>/assign-room/', HotelMerchantAssignRoomAPIView.as_view(), name='hotel-merchant-assign-room'),

    # Category and Room APIs
    path('categories/', RoomCategoryAPIView.as_view(), name='room-category-list-create'),
    path('categories/<uuid:pk>/', RoomCategoryDetailAPIView.as_view(), name='room-category-detail'),
    path('categories/<uuid:pk>/toggle/', RoomCategoryToggleView.as_view(), name='room-category-toggle'),
    path('categories-with-rooms/<uuid:category_id>/', RoomCategoryWithRoomsAPIView.as_view(), name='room-category-with-rooms'),
    path('rooms/', RoomListCreateAPIView.as_view(), name='room-list-create'),
    path('rooms/<int:pk>/', RoomDetailAPIView.as_view(), name='room-detail'),
    
    # Review APIs
    path('reviews/<uuid:pk>/', HotelReviewDetailAPIView.as_view(), name='hotel-review-detail'),
    path('reviews/', HotelReviewListCreateAPIView.as_view(), name='hotel-review-list-create'),
    path('reviews/<uuid:merchant_id>/create/', HotelReviewListCreateAPIView.as_view(), name='hotel-review-list-create'),
    
    # Public APIs
    path('home/', HotelHomeScreenAPIView.as_view(), name='hotel-home-screen'),
    path('hotels/<uuid:pk>/', HotelDetailAPIView.as_view(), name='hotel-detail'),
    path('checkin-checkout/', HotelCheckInListCreateView.as_view(), name='hotel-checkin-checkout-list-create'),
    path('checkin-checkout/<uuid:pk>/', HotelCheckInDetailView.as_view(), name='hotel-checkin-checkout-detail'),
]