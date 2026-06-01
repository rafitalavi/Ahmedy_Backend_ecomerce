from django.contrib import admin
from .models import Product, Category, Color, ProductVariant, ProductAttribute, AttributeValue, ProductImage    
admin.site.register(Product)
admin.site.register(Category)
admin.site.register(Color)
admin.site.register(ProductVariant)
admin.site.register(ProductAttribute)
admin.site.register(AttributeValue) 
# Register your models here.
