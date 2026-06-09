from django.urls import path
from .views import (
    CustomerEcommerceOrderListView, CustomerEcommerceOrderDetailView, CustomerHotelBookingDetailView,
    CustomerRestaurantOrderListView,
    CustomerHotelBookingListView, 
    CustomerBusBookingListView,
    CustomerRestaurantOrderDetailView,
    CustomerBusBookingDetailView,
    CustomerRecentActivitiesListView
)

urlpatterns = [
    # Recent Activities list
    path('recent/', CustomerRecentActivitiesListView.as_view()),

    # Each category has its own endpoint for the tabs
    path('ecomerce/orders/', CustomerEcommerceOrderListView.as_view()),
    
    path('restaurants/orders/', CustomerRestaurantOrderListView.as_view()),
    path('hotels/orders/', CustomerHotelBookingListView.as_view()),
    path('bus-services/orders/', CustomerBusBookingListView.as_view()),

    # Detail views when a user clicks a specific card
    path('ecomerce/orders/<str:order_id>/', CustomerEcommerceOrderDetailView.as_view()),
    path('restaurants/orders/<str:order_id>/', CustomerRestaurantOrderDetailView.as_view()),
    path('hotels/orders/<str:booking_id>/', CustomerHotelBookingDetailView.as_view()),
    path('bus-services/orders/<str:booking_id>/', CustomerBusBookingDetailView.as_view()),
]