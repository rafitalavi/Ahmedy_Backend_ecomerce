from decimal import Decimal
import json

from django.db import transaction
from .services import FinanceService, MpesaService
from .models import (
    EcommerceOrder, EcommerceOrderItem,
    EcommerceFinancialTransaction, MpesaPayment,
)
from django.shortcuts import get_object_or_404
from user_address.models import UserAddress
from .utils import BaseAPIView

class CreateOrderView(BaseAPIView):
    def post(self, request):
        user = request.user
        cart_items = user.cart_items.all()
        normalized_phone = MpesaService.normalize_phone(user.phone_number)
        
        # 1. Validate Cart
        if not cart_items.exists():
            return self.send_response(success=False, message="Cart empty", status_code=400)

        # 2. Get Address from Address ID
        address_id = request.data.get('address_id')
        if not address_id:
            return self.send_response(success=False, message="address_id is required", status_code=400)
        
        # Ensure the address belongs to the user and is active
        address = get_object_or_404(UserAddress, id=address_id, user=user, is_active=True)

        merchants = {item.product.merchant for item in cart_items}
        order_results = []

        try:
            # Use atomic transaction to ensure data integrity
            with transaction.atomic():
                for merchant in merchants:
                    m_items = cart_items.filter(product__merchant=merchant)
                    subtotal = Decimal('0.00')
                    item_details = []

                    # Calculate item totals
                    for item in m_items:
                        price = FinanceService.get_effective_price(item.product)
                        subtotal += (price * item.quantity)
                        item_details.append({'cart_item': item, 'price': price})

                    # Use coordinates from the UserAddress object
                    delivery_fee = FinanceService.get_delivery_fee(
                        merchant, 
                        address.latitude, 
                        address.longitude
                    )

                    # Create Order
                    order = EcommerceOrder.objects.create(
                        customer=user, 
                        merchant=merchant, 
                        subtotal=subtotal,
                        delivery_fee=delivery_fee, 
                        total_amount=subtotal + delivery_fee,
                        shipping_address=address.full_address  # Save snapshot of address
                    )

                    # Create Order Items
                    for detail in item_details:
                        EcommerceOrderItem.objects.create(
                            order=order, 
                            product=detail['cart_item'].product,
                            variant=detail['cart_item'].variant, 
                            color=detail['cart_item'].color,
                            quantity=detail['cart_item'].quantity, 
                            price_at_purchase=detail['price'],
                            customer_note=detail['cart_item'].instruction
                        )

                    # Financial Splits logic
                    m_comm = FinanceService.get_commission_amount(merchant.merchant_type, subtotal)
                    d_comm = FinanceService.get_commission_amount('DELIVERY', delivery_fee)

                    EcommerceFinancialTransaction.objects.create(
                        order=order, 
                        site_commission_from_merchant=m_comm,
                        site_delivery_commission=d_comm, 
                        total_delivery_charge=delivery_fee,
                        delivery_boy_net_earnings=delivery_fee - d_comm,
                        merchant_net_payout=subtotal - m_comm
                    )

                    # Initiate M-Pesa Payment
                    mp_res = MpesaService.initiate_stk_push(normalized_phone, order.total_amount, order.order_id)
                    
                    # Log the M-Pesa attempt
                    MpesaPayment.objects.create(
                        order=order, 
                        merchant_request_id=mp_res.get('MerchantRequestID'),
                        checkout_request_id=mp_res.get('CheckoutRequestID'),
                        amount=order.total_amount, 
                        phone_number=normalized_phone
                    )

                    order_results.append({
                        "order_id": order.order_id, 
                        "total": str(order.total_amount),
                        "merchant": merchant.shop_name
                    })

                # Clear cart only after all orders are successfully created
                cart_items.delete()

            return self.send_response(success=True, message="Orders created successfully", data=order_results, status_code=201)

        except Exception as e:
            # transaction.atomic() will automatically rollback database changes on error
            return self.send_response(success=False, message=str(e), status_code=500)

class MpesaCallbackView(BaseAPIView):
    permission_classes = [] 

    def get(self, request):
        return self.send_response(success=True, message="Mpesa callback endpoint - use POST for callbacks")

    def post(self, request):
        try:
            data = json.loads(request.body.decode('utf-8') or '{}')
        except json.JSONDecodeError:
            return self.send_response(success=False, message="Invalid JSON in callback", status_code=400)
        
        # Handle different callback structures
        if 'Body' in data and 'stkCallback' in data['Body']:
            stk_callback = data['Body']['stkCallback']
        elif 'stkCallback' in data:
            stk_callback = data['stkCallback']
        else:
            stk_callback = data
        
        result_code = str(stk_callback.get('ResultCode'))
        
        payment = MpesaPayment.objects.filter(
            merchant_request_id=stk_callback.get('MerchantRequestID'),
            checkout_request_id=stk_callback.get('CheckoutRequestID')
        ).first()

        if payment:
            payment.raw_callback_data = stk_callback
            if result_code == '0':
                if payment.is_successful and payment.order.is_paid:
                    payment.save(update_fields=['raw_callback_data'])
                    return self.send_response(success=True, message="Callback already processed")

                payment.is_successful = True
                # Extract MpesaReceiptNumber from CallbackMetadata
                callback_metadata = stk_callback.get('CallbackMetadata', {})
                items = callback_metadata.get('Item', [])
                for item in items:
                    if item.get('Name') == 'MpesaReceiptNumber':
                        payment.mpesa_receipt_number = item.get('Value')
                        break
                payment.order.is_paid = True
                payment.order.status = 'CONFIRMED'
                payment.order.save()
                # Reduce stock for each item
                for order_item in payment.order.items.all():
                    if order_item.variant_id and order_item.variant:
                        order_item.variant.stock -= order_item.quantity
                        order_item.variant.save()
                    elif order_item.product_id and order_item.product:
                        order_item.product.total_stock -= order_item.quantity
                        order_item.product.save()
            else:
                payment.is_successful = False
                payment.order.status = 'CANCELLED'
                payment.order.save()
            payment.save()

        return self.send_response(success=True, message="Callback processed")