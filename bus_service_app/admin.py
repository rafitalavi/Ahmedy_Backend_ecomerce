from django.contrib import admin
from .models import Bus, Seat, Trip, TripPoint, BusMerchantReview

# --- Inlines ---

class SeatInline(admin.TabularInline): 
    # Switching back to TabularInline often looks better for 
    # "Grid-like" data (Seats) once vertical_main is enabled.
    model = Seat
    extra = 0
    fields = ['seat_number', 'row_index', 'column_index', 'is_active']
    # Removing 'collapse' makes them visible immediately on the page
    can_delete = True 

class TripPointInline(admin.TabularInline):
    model = TripPoint
    extra = 0
    fields = ['point_type', 'name', 'time', 'order']

# --- Admin Classes ---

@admin.register(Bus)
class BusAdmin(admin.ModelAdmin):
    list_display = ['registration_number', 'total_seats_count', 'merchant', 'is_active']
    list_filter = ['merchant', 'is_active']
    
    # fieldsets ensure the Bus data stays together at the top
    fieldsets = (
        ("Bus Identity", {
            'fields': ('merchant', 'registration_number', 'image')
        }),
        ("Capacity & Layout", {
            'fields': (('rows', 'columns', 'total_seats_count'), 'is_active'),
        }),
    )
    
    inlines = [SeatInline]

@admin.register(Trip)
class TripAdmin(admin.ModelAdmin):
    list_display = ['trip_name', 'bus', 'trip_date', 'status', 'price_per_seat']
    list_filter = ['status', 'trip_date', 'merchant']
    search_fields = ['trip_name']
    
    fieldsets = (
        ("General Info", {
            'fields': ('merchant', 'bus', 'trip_name', 'price_per_seat')
        }),
        ("Schedule & Details", {
            'fields': (('trip_date', 'status'), ('approx_required_time', 'approx_distance'), 'about_tour', 'is_active')
        }),
    )
    
    inlines = [TripPointInline]

