"""
URL configuration for core project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.0/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path , include
from django.conf import settings
from django.conf.urls.static import static
from rest_framework_simplejwt.views import TokenRefreshView
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/auth/', include('accounts.urls')),
    path('api/countries/', include('countries.urls')),
    path('api/restaurant/', include('restaurant_app.urls')),
    path('api/hotel/', include('hotel_app.urls')),
    path('api/ecommerce/', include('ecommerce_app.urls')),
    path('api/bus/', include('bus_service_app.urls')),
    path('api/checkout/', include('checkout.urls')),
    path('api/address/', include('user_address.urls')),
    path('api/orders/', include('orders.urls')),
    path('api/customer-orders/', include('customer_order_lists.urls')),
    path('api/locations/', include('user_locations.urls')),
    path('api/delivery/', include('delivery_app.urls')),
    path('api/notifications/', include('notifications_app.urls')),
    path('api/withdrawal/', include('withdrawal_app.urls')),
    path('api/fcm/', include('fcm_token_app.urls')),
    
    path('api/token/refresh/', TokenRefreshView.as_view()),
    path('api/schema/', SpectacularAPIView.as_view(), name='schema'),
    path('api/docs/', SpectacularSwaggerView.as_view(url_name='schema')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
