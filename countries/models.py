from django.db import models

# Create your models here.
class CountryCurrency(models.Model):
    country = models.CharField(max_length=100, unique=True)
    currency_code = models.CharField(max_length=10)
    currency_name = models.CharField(max_length=64)

    def __str__(self):
        return f"{self.country} - {self.currency_code}"
