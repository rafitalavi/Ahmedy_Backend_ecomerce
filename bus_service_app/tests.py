from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APITestCase
from accounts.models import MerchantProfile
from bus_service_app.models import Bus, Trip

User = get_user_model()

class TripPATCHTests(APITestCase):
    def setUp(self):
        # 1. Create a merchant user
        self.merchant_user = User.objects.create_user(
            email="merchant@example.com",
            password="password123",
            role=User.RoleChoices.MERCHANT,
            full_name="Bus Merchant",
            is_active=True
        )
        self.merchant_profile = MerchantProfile.objects.create(
            user=self.merchant_user,
            merchant_type=MerchantProfile.MerchantType.BUS,
            shop_name="Merchant Transport"
        )
        
        # 2. Create another merchant user (for isolation testing)
        self.other_merchant_user = User.objects.create_user(
            email="other@example.com",
            password="password123",
            role=User.RoleChoices.MERCHANT,
            full_name="Other Merchant",
            is_active=True
        )
        self.other_merchant_profile = MerchantProfile.objects.create(
            user=self.other_merchant_user,
            merchant_type=MerchantProfile.MerchantType.BUS,
            shop_name="Other Transport"
        )
        
        # 3. Create buses
        self.bus = Bus.objects.create(
            merchant=self.merchant_profile,
            registration_number="KCD 111A",
            total_seats_count=40,
            rows=10,
            columns=4,
            is_active=True
        )
        self.inactive_bus = Bus.objects.create(
            merchant=self.merchant_profile,
            registration_number="KCD 222B",
            total_seats_count=40,
            rows=10,
            columns=4,
            is_active=False
        )
        self.other_bus = Bus.objects.create(
            merchant=self.other_merchant_profile,
            registration_number="KCD 333C",
            total_seats_count=40,
            rows=10,
            columns=4,
            is_active=True
        )

        # 4. Create trips
        self.scheduled_trip = Trip.objects.create(
            merchant=self.merchant_profile,
            bus=self.bus,
            trip_name="Nairobi-Mombasa",
            price_per_seat=1200.00,
            trip_date="2026-08-01",
            status="SCHEDULED"
        )
        self.completed_trip = Trip.objects.create(
            merchant=self.merchant_profile,
            bus=self.bus,
            trip_name="Nairobi-Kisumu",
            price_per_seat=1500.00,
            trip_date="2026-07-20",
            status="COMPLETED"
        )

        # Authenticate merchant
        self.client.force_authenticate(user=self.merchant_user)

    def test_patch_incomplete_trip_success(self):
        url = f"/api/bus/trips/{self.scheduled_trip.id}/"
        data = {
            "trip_name": "Nairobi-Mombasa Express",
            "price_per_seat": 1300.00
        }
        response = self.client.patch(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        
        self.scheduled_trip.refresh_from_db()
        self.assertEqual(self.scheduled_trip.trip_name, "Nairobi-Mombasa Express")
        self.assertEqual(float(self.scheduled_trip.price_per_seat), 1300.00)

    def test_patch_completed_trip_fails(self):
        url = f"/api/bus/trips/{self.completed_trip.id}/"
        data = {
            "trip_name": "Completed Trip Edit Attempt"
        }
        response = self.client.patch(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(response.data["success"])
        self.assertEqual(response.data["message"], "Cannot edit a completed trip.")

        self.completed_trip.refresh_from_db()
        self.assertNotEqual(self.completed_trip.trip_name, "Completed Trip Edit Attempt")

    def test_patch_trip_with_inactive_bus_fails(self):
        url = f"/api/bus/trips/{self.scheduled_trip.id}/"
        data = {
            "bus": self.inactive_bus.id
        }
        response = self.client.patch(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(response.data["success"])
        self.assertEqual(response.data["message"], "Cannot update trip: The selected bus is currently inactive.")

    def test_patch_trip_with_other_merchant_bus_fails(self):
        url = f"/api/bus/trips/{self.scheduled_trip.id}/"
        data = {
            "bus": self.other_bus.id
        }
        response = self.client.patch(url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertFalse(response.data["success"])
        self.assertEqual(response.data["message"], "Bus not found or unauthorized.")
