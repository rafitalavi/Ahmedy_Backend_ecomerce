from rest_framework import serializers
from .models import CountryCurrency


class CountryCurrencySerializer(serializers.ModelSerializer):
    class Meta:
        model = CountryCurrency
        fields = ['id', 'country', 'currency_code', 'currency_name']
        read_only_fields = ['id']
