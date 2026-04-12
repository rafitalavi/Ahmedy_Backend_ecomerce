from .models import CountryCurrency
from rest_framework import viewsets
from .serializers import CountryCurrencySerializer


class CountryCurrencyViewSet(viewsets.ModelViewSet):
    queryset = CountryCurrency.objects.all()
    serializer_class = CountryCurrencySerializer
    filterset_fields = ['country', 'currency_code', 'currency_name']
    search_fields = ['country', 'currency_code', 'currency_name']
    ordering_fields = ['country', 'currency_code', 'currency_name']
    ordering = ['country']
    pagination_class = None
