from django.contrib import admin
from .models import Product, Category, Color, ProductVariant, ProductAttribute, AttributeValue, ProductImage    
admin.site.register(Product)
admin.site.register(Category)
# Register your models here.
