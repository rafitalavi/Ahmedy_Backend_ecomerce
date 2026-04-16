from django.contrib import admin
from django.utils.html import format_html
from .models import FoodCategory, Food, FoodExtraImage

class FoodExtraImageInline(admin.TabularInline):
    model = FoodExtraImage
    extra = 3
    max_num = 3

from django.contrib import admin
from django.utils.html import format_html
from .models import FoodCategory, Food

class FoodInline(admin.TabularInline):  # 👈 Use TabularInline for the table look
    model = Food
    extra = 0
    show_change_link = True
    
    # Define the columns exactly like your screenshot
    fields = ('display_thumbnail', 'name', 'price', "description",'is_active')
    readonly_fields = ('display_thumbnail',) # Image preview must be readonly

    def display_thumbnail(self, obj):
        if obj.thumbnail:
            return format_html('<img src="{}" style="width: 50px; height: 50px; border-radius: 4px; object-fit: cover;" />', obj.thumbnail.url)
        return "No Image"
    display_thumbnail.short_description = 'Display thumbnail'

@admin.register(FoodCategory)
class FoodCategoryAdmin(admin.ModelAdmin):
    # This creates the "General" tab for category fields
    fieldsets = (
        ("General", {
            "fields": ("merchant", "name", "description", "image", "is_active")
        }),
    )
    
    # This puts the Food Table under the "Foods" tab
    inlines = [FoodInline]
    
    list_display = ('display_image', 'name', 'merchant', 'is_active')

    def display_image(self, obj):
        if obj.image:
            return format_html('<img src="{}" style="width: 50px; height: 50px; border-radius: 5px; object-fit: cover;" />', obj.image.url)
        return "No Image"

@admin.register(Food)
class FoodAdmin(admin.ModelAdmin):
    list_display = ('display_thumbnail', 'name', 'category', 'price', 'is_active')
    
    # Fieldsets for the Food detail page to keep "General" and "Extras" separate
    fieldsets = (
        ("General", {
            "fields": ("merchant", "category", "name", "price", "description", "thumbnail", "is_active")
        }),
    )
    
    inlines = [FoodExtraImageInline]

    def display_thumbnail(self, obj):
        if obj.thumbnail:
            return format_html('<img src="{}" style="width: 45px; height: 45px; border-radius: 4px;" />', obj.thumbnail.url)
        return "No Image"