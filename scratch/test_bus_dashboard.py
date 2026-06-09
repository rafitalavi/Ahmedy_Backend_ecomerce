import os
import django
import sys

# Setup django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'core.settings')
django.setup()

from django.contrib.auth import get_user_model
from accounts.models import MerchantProfile
from bus_service_app.models import Bus, Trip
from orders.models import BusBookingOrder
from rest_framework_simplejwt.tokens import RefreshToken

User = get_user_model()

def test_dashboard():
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
        print(f"Created test user: {email}")
    else:
        print(f"Test user already exists: {email}")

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
    if not created and profile.merchant_type != MerchantProfile.MerchantType.BUS:
        profile.merchant_type = MerchantProfile.MerchantType.BUS
        profile.save()
        print("Updated existing profile to BUS merchant type.")
    else:
        print("Bus MerchantProfile is ready.")

    # 3. Create a Bus and Trip if none exist
    if not Bus.objects.filter(merchant=profile).exists():
        bus = Bus.objects.create(
            merchant=profile,
            registration_number="KCD 123X",
            total_seats_count=40,
            rows=10,
            columns=4
        )
        print(f"Created test bus: {bus.registration_number}")
    else:
        bus = Bus.objects.filter(merchant=profile).first()
        print(f"Using existing bus: {bus.registration_number}")

    if not Trip.objects.filter(merchant=profile).exists():
        trip = Trip.objects.create(
            merchant=profile,
            bus=bus,
            trip_name="Nairobi to Mombasa Express",
            price_per_seat=1200.00,
            trip_date="2026-06-10",
            status="SCHEDULED"
        )
        print(f"Created test trip: {trip.trip_name}")
    else:
        trip = Trip.objects.filter(merchant=profile).first()
        print(f"Using existing trip: {trip.trip_name}")

    # 4. Generate JWT Access Token
    refresh = RefreshToken.for_user(user)
    access_token = str(refresh.access_token)
    print("\nGenerated JWT Access Token successfully:")
    print(access_token)

    # 5. Let's make an API call locally using Django's Test Client
    from django.test import Client
    client = Client()
    response = client.get(
        '/api/bus/merchant/dashboard/',
        HTTP_AUTHORIZATION=f'Bearer {access_token}'
    )
    
    print("\nAPI Response Status Code:", response.status_code)
    print("API Response Content:")
    import json
    print(json.dumps(response.json(), indent=2))

if __name__ == '__main__':
    test_dashboard()
