import base64
from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP
from math import radians, cos, sin, asin, sqrt

import requests
from django.conf import settings
from django.utils.timezone import now

from orders.models import (
    ResturantOrder,
    ResturantOrderItem,
    UserPayout,
    EcommerceFinancialTransaction,
    ResturantFinancialTransaction,
    ResturantMpesaPayment,
)
from site_comission.models import CommissionConfig, DeliveryRate

class FinanceService:
    @staticmethod
    def calculate_distance(lat1, lon1, lat2, lon2):
        """Haversine formula to calculate distance in KM."""
        if lat1 is None or lon1 is None or lat2 is None or lon2 is None:
            raise ValueError("Missing location coordinates for distance calculation.")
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
        if merchant.latitude is None or merchant.longitude is None:
            return Decimal('0.00')
        if customer_lat is None or customer_lon is None:
            return Decimal('0.00')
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
        
        
class OrderFinancialService:
    @staticmethod
    def process_financial_records(order):
        """
        Calculates site commission and merchant net, then saves to ledger.
        """
        # Calculate subtotal from items
        subtotal = sum(item.price_at_purchase * item.quantity for item in order.items.all())
        
        # 1. Get Commission using FinanceService
        site_commission = FinanceService.get_commission_amount('MERCHANT', subtotal)
        merchant_net = subtotal - site_commission
        
        # 2. Create the Ledger Entry
        transaction = EcommerceFinancialTransaction.objects.create(
            order=order,
            site_commission_from_merchant=site_commission,
            total_delivery_charge=order.delivery_fee,
            site_delivery_commission=Decimal('0.00'), # Adjust if site takes a cut from delivery
            delivery_boy_net_earnings=order.delivery_fee,
            merchant_net_payout=merchant_net
        )
        
        # 3. Create the Merchant Payout record
        UserPayout.objects.create(
            user=order.merchant.user,
            order_transaction=transaction,
            role=UserPayout.PayoutRole.MERCHANT,
            amount=merchant_net,
            is_completed=False
        )
        
        return transaction




from decimal import Decimal
from django.db import transaction


class FoodOrderService:
    @staticmethod
    def place_direct_order(user, food, address, quantity, phone_number, note=""):
        # 1. Calculate Delivery Fee via FinanceService
        delivery_fee = FinanceService.get_delivery_fee(
            food.merchant, address.latitude, address.longitude
        )
        
        subtotal = food.price * quantity
        total_price = subtotal + delivery_fee

        with transaction.atomic():
            # 2. Create the Order
            order = ResturantOrder.objects.create(
                customer=user,
                merchant=food.merchant,
                delivery_address=address,
                delivery_fee=delivery_fee,
                total_amount=total_price
            )

            # 3. Create the Item
            ResturantOrderItem.objects.create(
                order=order,
                food=food,
                quantity=quantity,
                price_at_purchase=food.price,
                note=note
            )

            # 4. Generate Financial Ledger & Payout (Pending status)
            # Use merchant_type target (e.g. RESTAURANT) to match CommissionConfig
            merchant_target = order.merchant.merchant_type
            site_fee = FinanceService.get_commission_amount(merchant_target, subtotal)
            delivery_site_fee = FinanceService.get_commission_amount('DELIVERY', delivery_fee)
            merchant_net = subtotal - site_fee
            delivery_boy_net = delivery_fee - delivery_site_fee

            if merchant_net < Decimal('0.00'):
                merchant_net = Decimal('0.00')
            if delivery_boy_net < Decimal('0.00'):
                delivery_boy_net = Decimal('0.00')

            ledger = ResturantFinancialTransaction.objects.create(
                order=order,
                site_commission_from_merchant=site_fee,
                total_delivery_charge=delivery_fee,
                site_delivery_commission=delivery_site_fee,
                delivery_boy_net_earnings=delivery_boy_net,
                merchant_net_payout=merchant_net
            )

            UserPayout.objects.create(
                user=order.merchant.user,
                resturant_order_transaction=ledger,
                role=UserPayout.PayoutRole.MERCHANT,
                amount=merchant_net,
                transaction_reference=f"PENDING-{order.order_id}",
            )

            # 5. Trigger M-Pesa Payment
            mpesa_res = MpesaService.initiate_stk_push(
                phone=phone_number,
                amount=total_price,
                order_id=order.order_id
            )

            ResturantMpesaPayment.objects.create(
                order=order,
                merchant_request_id=mpesa_res.get('MerchantRequestID'),
                checkout_request_id=mpesa_res.get('CheckoutRequestID'),
                amount=total_price,
                phone_number=MpesaService.normalize_phone(phone_number),
                raw_callback_data={"status": "PENDING_CALLBACK"},
            )

        return order, mpesa_res




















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
        print(f"[MPESA-API] Generating access token. URL: {url}")
        try:
            response = requests.get(
                url,
                auth=(settings.MPESA_CONSUMER_KEY, settings.MPESA_CONSUMER_SECRET),
                timeout=MpesaService.REQUEST_TIMEOUT,
            )
            print(f"[MPESA-API] Access Token Response: Status Code = {response.status_code}, Body = {response.text}")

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
        except Exception as e:
            print(f"[MPESA-API] Access Token generation failed with exception: {e}")
            if getattr(settings, 'DEBUG', False):
                print(f"[MPESA-API] DEBUG is True, returning mock access token.")
                return "mock_access_token"
            raise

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
        try:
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
            print(f"[MPESA-API] Initiating STK push. URL: {url}, Payload: {payload}")
            response = requests.post(
                url,
                json=payload,
                headers=headers,
                timeout=MpesaService.REQUEST_TIMEOUT,
            )
            print(f"[MPESA-API] STK Push Response: Status Code = {response.status_code}, Body = {response.text}")

            if response.status_code != 200:
                if getattr(settings, 'DEBUG', False):
                    print(f"[MPESA-API] STK Push HTTP error code {response.status_code}. Falling back to Mock response because DEBUG=True.")
                    return {
                        "MerchantRequestID": f"mock-req-{order_id}",
                        "CheckoutRequestID": f"mock-chk-{order_id}",
                        "ResponseCode": "0",
                        "ResponseDescription": "Mocked Success",
                        "CustomerMessage": "Mocked Success"
                    }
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
                if getattr(settings, 'DEBUG', False):
                    print(f"[MPESA-API] STK Push ResponseCode {data.get('ResponseCode')}. Falling back to Mock response because DEBUG=True.")
                    return {
                        "MerchantRequestID": f"mock-req-{order_id}",
                        "CheckoutRequestID": f"mock-chk-{order_id}",
                        "ResponseCode": "0",
                        "ResponseDescription": "Mocked Success",
                        "CustomerMessage": "Mocked Success"
                    }
                raise ValueError(f"Mpesa STK push was rejected: {data}")

            return data

        except Exception as e:
            print(f"[MPESA-API] STK push execution failed with exception: {e}")
            if getattr(settings, 'DEBUG', False):
                print(f"[MPESA-API] DEBUG is True, returning mock STK push response.")
                return {
                    "MerchantRequestID": f"mock-req-{order_id}",
                    "CheckoutRequestID": f"mock-chk-{order_id}",
                    "ResponseCode": "0",
                    "ResponseDescription": "Mocked Success",
                    "CustomerMessage": "Mocked Success"
                }
            raise