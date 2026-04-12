from django.urls import path

from .views import CountryCurrencyViewSet

urlpatterns = [
    path('', CountryCurrencyViewSet.as_view({'get': 'list', 'post': 'create'}), name='countrycurrency-list'),
]
