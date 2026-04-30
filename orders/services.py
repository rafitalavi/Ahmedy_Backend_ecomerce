import base64
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from math import radians, cos, sin, asin, sqrt

import requests
from django.conf import settings
from django.utils.timezone import now

from site_comission.models import CommissionConfig, DeliveryRate

class FinanceService:
    @staticmethod
    def calculate_distance(lat1, lon1, lat2, lon2):
        """Haversine formula to calculate distance in KM."""
        lat1, lon1, lat2, lon2 = map(radians, [float(lat1), float(lon1), float(lat2), float(lon2)])
        a = sin((lon2 - lon1)/2)**2 + cos(lat1) * cos(lat2) * sin((lat2 - lat1)/2)**2
        return 6371 * 2 * asin(sqrt(a))

    @staticmethod
    def get_effective_price(product):
        """Calculates price after applying active discounts."""
        current_date = now().date()
        if (product.is_discountable and 
            (product.start_date is None or product.start_date <= current_date) and 
            (product.end_date is None or product.end_date >= current_date)):
            
            discount = (product.base_price * Decimal(product.discount_percent)) / 100
            return product.base_price - discount
        return product.base_price

    @staticmethod
    def get_delivery_fee(merchant, customer_lat, customer_lon):
        """Calculates fee based on country rates and distance."""
        try:
            rates = DeliveryRate.objects.get(country=merchant.country, is_active=True)
            dist = FinanceService.calculate_distance(merchant.latitude, merchant.longitude, customer_lat, customer_lon)
            fee = rates.base_price + (rates.rate_per_km * Decimal(dist))
            return max(fee, rates.minimum_total_fee)
        except DeliveryRate.DoesNotExist:
            return Decimal('0.00')
        
    @staticmethod
    def get_commission_amount(target_type, amount):
        """Deducts site charge based on CommissionConfig."""
        try:
            config = CommissionConfig.objects.get(target=target_type, is_active=True)
            if config.fee_type == CommissionConfig.FeeType.PERCENTAGE:
                return (amount * config.value) / 100
            return config.value
        except CommissionConfig.DoesNotExist:
            return Decimal('0.00')

class MpesaService:
    REQUEST_TIMEOUT = 30

    @staticmethod
    def validate_settings():
        required_settings = {
            'MPESA_CONSUMER_KEY': settings.MPESA_CONSUMER_KEY,
            'MPESA_CONSUMER_SECRET': settings.MPESA_CONSUMER_SECRET,
            'MPESA_SHORTCODE': settings.MPESA_SHORTCODE,
            'MPESA_PASSKEY': settings.MPESA_PASSKEY,
            'MPESA_CALLBACK_URL': settings.MPESA_CALLBACK_URL,
        }

        missing = [name for name, value in required_settings.items() if not value]
        if missing:
            raise ValueError(f"Missing M-Pesa configuration: {', '.join(missing)}")

    @staticmethod
    def get_access_token():
        MpesaService.validate_settings()
        url = "https://sandbox.safaricom.co.ke/oauth/v1/generate?grant_type=client_credentials"
        response = requests.get(
            url,
            auth=(settings.MPESA_CONSUMER_KEY, settings.MPESA_CONSUMER_SECRET),
            timeout=MpesaService.REQUEST_TIMEOUT,
        )

        if response.status_code != 200:
            raise ValueError(
                f"Mpesa access token request failed ({response.status_code}): {response.text}"
            )

        try:
            data = response.json()
        except ValueError as exc:
            raise ValueError(
                f"Mpesa access token response is not valid JSON: {response.text}"
            ) from exc

        access_token = data.get('access_token')
        if not access_token:
            raise ValueError(
                f"Mpesa access token missing in response: {data}"
            )

        return access_token

    @staticmethod
    def normalize_phone(phone):
        if not phone:
            raise ValueError("Mpesa STK push requires a phone number.")

        normalized = ''.join(ch for ch in str(phone) if ch.isdigit())

        if normalized.startswith('0') and len(normalized) == 10:
            normalized = '254' + normalized[1:]
        elif len(normalized) == 9:
            normalized = '254' + normalized
        elif normalized.startswith('254') and len(normalized) == 12:
            pass
        else:
            raise ValueError(
                f"Invalid phone number format for Mpesa: {phone!r}. "
                "Expected Kenyan number like 07XXXXXXXX, 2547XXXXXXXX or +2547XXXXXXXX."
            )

        if len(normalized) != 12 or not normalized.isdigit():
            raise ValueError(
                f"Invalid normalized Mpesa phone number: {normalized!r}. "
                "Must be 12 digits starting with '254'."
            )

        return normalized

    @staticmethod
    def initiate_stk_push(phone, amount, order_id):
        """Triggers STK Push via Daraja API."""
        access_token = MpesaService.get_access_token()
        timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
        
        # Password: Base64(ShortCode + PassKey + Timestamp)
        password = base64.b64encode(f"{settings.MPESA_SHORTCODE}{settings.MPESA_PASSKEY}{timestamp}".encode()).decode()

        phone = MpesaService.normalize_phone(phone)
        rounded_amount = int(
            Decimal(amount).quantize(Decimal('1'), rounding=ROUND_HALF_UP)
        )
        
        payload = {
            "BusinessShortCode": settings.MPESA_SHORTCODE,
            "Password": password,
            "Timestamp": timestamp,
            "TransactionType": "CustomerPayBillOnline",
            "Amount": rounded_amount,
            "PartyA": phone,
            "PartyB": settings.MPESA_SHORTCODE,
            "PhoneNumber": phone,
            "CallBackURL": settings.MPESA_CALLBACK_URL,
            "AccountReference": order_id,
            "TransactionDesc": f"Order {order_id}"
        }

        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        url = "https://sandbox.safaricom.co.ke/mpesa/stkpush/v1/processrequest"
        response = requests.post(
            url,
            json=payload,
            headers=headers,
            timeout=MpesaService.REQUEST_TIMEOUT,
        )

        if response.status_code != 200:
            raise ValueError(
                f"Mpesa STK push failed ({response.status_code}): {response.text}"
            )

        try:
            data = response.json()
        except ValueError as exc:
            raise ValueError(
                f"Mpesa STK push response is not valid JSON: {response.text}"
            ) from exc

        if data.get('ResponseCode') != '0':
            raise ValueError(f"Mpesa STK push was rejected: {data}")

        return data