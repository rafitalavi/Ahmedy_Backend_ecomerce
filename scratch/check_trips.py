import os
import django
from datetime import date

# Setup Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'core.settings')
django.setup()

from bus_service_app.models import Trip, TripPoint
from accounts.models import User, MerchantProfile

def check_trips_data():
    print("--- Checking All Trips in Database ---")
    trips = Trip.objects.all()
    print(f"Total trips: {trips.count()}")
    for t in trips:
        print(f"\nTrip ID: {t.id}")
        print(f"  Name: {t.trip_name}")
        print(f"  Date: {t.trip_date} (Today: {date.today()})")
        print(f"  Status: {t.status}")
        print(f"  Is Active: {t.is_active}")
        print(f"  Merchant: {t.merchant.shop_name if t.merchant else 'None'} (Country: {t.merchant.country if t.merchant else 'None'})")
        
        points = t.points.all()
        print(f"  Points ({points.count()}):")
        for p in points:
            print(f"    - {p.point_type}: {p.name} at {p.time} (Order: {p.order})")

    print("\n--- Checking Active & Scheduled Trips for Search ---")
    active_scheduled = Trip.objects.filter(is_active=True, status='SCHEDULED')
    print(f"Active & Scheduled: {active_scheduled.count()}")
    for t in active_scheduled:
        print(f"  ID: {t.id} | Name: {t.trip_name} | Date: {t.trip_date}")

if __name__ == '__main__':
    check_trips_data()
