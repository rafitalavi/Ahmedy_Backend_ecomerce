from django.contrib import admin
from django.utils.html import format_html
from .models import RoomCategory, RoomCategoryExtraImage, Room, HotelReview

# --- Inlines ---

class RoomCategoryExtraImageInline(admin.TabularInline):
    model = RoomCategoryExtraImage
    extra = 1
    readonly_fields = ('image_preview',)

    def image_preview(self, obj):
        if obj.image:
            return format_html('<img src="{}" style="width: 50px; height: 50px; object-fit: cover;" />', obj.image.url)
        return "No Image"

class RoomInline(admin.TabularInline):
    model = Room
    extra = 1
    fields = ('room_number_or_name', 'max_persons', 'is_active')

# --- ModelAdmins ---

@admin.register(RoomCategory)
class RoomCategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'merchant', 'cost_per_day', 'is_active', 'thumbnail_preview', 'created_at')
    list_filter = ('is_active', 'merchant', 'created_at')
    search_fields = ('name', 'merchant__shop_name')
    inlines = [RoomCategoryExtraImageInline, RoomInline]
    list_editable = ('is_active', 'cost_per_day')
    
    def thumbnail_preview(self, obj):
        if obj.thumbnail:
            return format_html('<img src="{}" style="width: 50px; border-radius: 5px;" />', obj.thumbnail.url)
        return "No Thumbnail"
    
    thumbnail_preview.short_description = 'Thumbnail'

@admin.register(Room)
class RoomAdmin(admin.ModelAdmin):
    list_display = ('room_number_or_name', 'category', 'max_persons', 'is_active')
    list_filter = ('is_active', 'category', 'category__merchant')
    search_fields = ('room_number_or_name', 'category__name')
    autocomplete_fields = ('category',) # Useful if you have many categories

@admin.register(HotelReview)
class HotelReviewAdmin(admin.ModelAdmin):
    list_display = ('marchent', 'user', 'rating', 'created_at')
    list_filter = ('rating', 'created_at', 'marchent')
    search_fields = ('user__full_name', 'marchent__shop_name', 'comment')
    readonly_fields = ('id', 'created_at')
    
    # Custom color coding for ratings in Jazmin
    def rating(self, obj):
        return obj.rating