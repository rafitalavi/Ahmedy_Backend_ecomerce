import os
import django
import sys
import json
import requests

# Setup django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'core.settings')
django.setup()

from django.contrib.auth import get_user_model
from rest_framework_simplejwt.tokens import RefreshToken
from bus_service_app.models import Trip

User = get_user_model()

def test_live_patch():
    email = "test_bus_merchant@example.com"
    user = User.objects.get(email=email)
    trip = Trip.objects.filter(merchant=user.merchant_profile).first()

    # Reset trip status to SCHEDULED
    trip.status = 'SCHEDULED'
    trip.save()

    refresh = RefreshToken.for_user(user)
    access_token = str(refresh.access_token)

    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json"
    }

    url = f"http://localhost/api/bus/trips/{trip.id}/"
    print(f"Sending PATCH request to live server: {url}")
    data = {"trip_name": "Live Server PATCH Test"}

    try:
        response = requests.patch(url, json=data, headers=headers)
        print("Status:", response.status_code)
        print("Response:", response.text)
    except Exception as e:
        print("HTTP request failed:", e)

if __name__ == '__main__':
    test_live_patch()
