import os
import django
import sys
import json

# Setup django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'core.settings')
django.setup()

from django.contrib.auth import get_user_model
from accounts.models import MerchantProfile
from bus_service_app.models import Bus, Trip
from rest_framework_simplejwt.tokens import RefreshToken

User = get_user_model()

def test_patch():
    # 1. Create or get test bus merchant user
    email = "test_bus_merchant@example.com"
    user, created = User.objects.get_or_create(
        email=email,
        defaults={
            "role": User.RoleChoices.MERCHANT,
            "full_name": "Test Bus Merchant",
            "is_active": True
        }
    )
    if created:
        user.set_password("testpassword123")
        user.save()

    # 2. Create or get MerchantProfile
    profile, created = MerchantProfile.objects.get_or_create(
        user=user,
        defaults={
            "merchant_type": MerchantProfile.MerchantType.BUS,
            "shop_name": "Smart Bus Transports",
            "road_street": "123 Bus Lane",
            "city": "Nairobi",
            "postal_code": "00100"
        }
    )

    # 3. Create a Bus and Trip if none exist
    bus = Bus.objects.filter(merchant=profile).first()
    if not bus:
        bus = Bus.objects.create(
            merchant=profile,
            registration_number="KCD 123X",
            total_seats_count=40,
            rows=10,
            columns=4
        )

    trip = Trip.objects.filter(merchant=profile).first()
    if not trip:
        trip = Trip.objects.create(
            merchant=profile,
            bus=bus,
            trip_name="Nairobi to Mombasa Express",
            price_per_seat=1200.00,
            trip_date="2026-06-10",
            status="SCHEDULED"
        )

    print(f"Testing PATCH on trip ID {trip.id} with status {trip.status}")

    # Generate JWT Access Token
    refresh = RefreshToken.for_user(user)
    access_token = str(refresh.access_token)

    from django.test import Client
    client = Client()

    # 1. Try to patch incomplete trip with points
    print("\n--- 1. PATCH Incomplete Trip with Points ---")
    trip.status = 'SCHEDULED'
    trip.save()

    patch_data = {
        "trip_name": "New Trip Name - Updated with Points",
        "price_per_seat": 1400.00,
        "points": [
            {
                "point_type": "PICKUP",
                "name": "Nairobi Terminal",
                "time": "08:30:00",
                "latitude": -1.2833,
                "longitude": 36.8167,
                "order": 1
            },
            {
                "point_type": "DROPOFF",
                "name": "Mombasa Station",
                "time": "14:30:00",
                "latitude": -4.0435,
                "longitude": 39.6682,
                "order": 2
            }
        ]
    }

    response = client.patch(
        f'/api/bus/trips/{trip.id}/',
        data=json.dumps(patch_data),
        content_type="application/json",
        HTTP_AUTHORIZATION=f'Bearer {access_token}'
    )
    print("Status:", response.status_code)
    print("Response:", json.dumps(response.json(), indent=2))

if __name__ == '__main__':
    test_patch()
