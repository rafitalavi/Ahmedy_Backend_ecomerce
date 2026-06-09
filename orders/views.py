from decimal import Decimal
import json
from rest_framework import status, permissions
from django.db import transaction
from .services import FinanceService, MpesaService , FoodOrderService
from .models import (
    EcommerceOrder, EcommerceOrderItem,
    EcommerceFinancialTransaction, MpesaPayment, ResturantMpesaPayment, BusBookingOrder,
    BusBookingMpesaPayment,
    BusFinancialTransaction,
    HotelBookingOrder, HotelBookingOrderItem, HotelBookingMpesaPayment, HotelFinancialTransaction,
    OrderRefund,
    ResturantOrder,
)
from accounts.models import MerchantProfile
from restaurant_app.models import Food
from django.shortcuts import get_object_or_404
from user_address.models import UserAddress
from .utils import BaseAPIView ,StandardResultsSetPagination, send_order_confirmation_email
from .serializers import (
    FoodCheckoutSerializer,
    BusBookingCreateSerializer,
    BusBookingOrderSerializer,
    CancelOrderRefundSerializer,
    MerchantOrderSerializer,
    MerchantOrderDetailSerializer,
    HotelBookingOrderSerializer,
    HotelBookingCreateSerializer,
    HotelBookingListSerializer,
    HotelBookingMpesaPaymentSerializer,
    HotelBookingAvailabilitySerializer
)
class CreateOrderView(BaseAPIView):
    def post(self, request):
        user = request.user
        cart_items = user.cart_items.all()
        
        # 1. Validate Cart
        if not cart_items.exists():
            return self.send_response(success=False, message="Cart empty", status_code=400)

        # 2. Validate Phone Number for M-Pesa
        phone_number = request.data.get('phone_number')
        if not phone_number:
            return self.send_response(
                success=False,
                message="phone_number is required.",
                status_code=status.HTTP_400_BAD_REQUEST
            )

        try:
            normalized_phone = MpesaService.normalize_phone(phone_number)
        except ValueError as e:
            return self.send_response(
                success=False, 
                message=str(e), 
                status_code=status.HTTP_400_BAD_REQUEST
            )

        # 3. Get Address from Address ID
        address_id = request.data.get('address_id')
        if not address_id:
            return self.send_response(success=False, message="address_id is required", status_code=400)
        
      
        address = get_object_or_404(UserAddress, id=address_id, user=user)

        if address.latitude is None or address.longitude is None:
            return self.send_response(
                success=False,
                message="Shipping address must include latitude and longitude.",
                status_code=400
            )

        merchants = {item.product.merchant for item in cart_items}
        order_results = []

        try:

            with transaction.atomic():
                for merchant in merchants:
                    m_items = cart_items.filter(product__merchant=merchant)
                    subtotal = Decimal('0.00')
                    item_details = []

                   
                    for item in m_items:
                        price = FinanceService.get_effective_price(item.product)
                        subtotal += (price * item.quantity)
                        item_details.append({'cart_item': item, 'price': price})

                    if merchant.latitude is None or merchant.longitude is None:
                        return self.send_response(
                            success=False,
                            message=f"Merchant {merchant.shop_name} has no location coordinates.",
                            status_code=400
                        )

                    delivery_fee = FinanceService.get_delivery_fee(
                        merchant, 
                        address.latitude, 
                        address.longitude
                    )

                   
                    order = EcommerceOrder.objects.create(
                        customer=user, 
                        merchant=merchant, 
                        subtotal=subtotal,
                        delivery_fee=delivery_fee, 
                        total_amount=subtotal + delivery_fee,
                        shipping_address=address.full_address,
                        delivery_address=address
                    )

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
                        phone_number=normalized_phone,
                        raw_callback_data={"status": "PENDING_CALLBACK"}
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


class FoodOrderCreateView(BaseAPIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        # Use serializer for cleaner extraction and validation
        serializer = FoodCheckoutSerializer(data=request.data, context={'request': request})
        
        if not serializer.is_valid():
            return self.send_response(
                success=False,
                message="Validation failed.",
                data=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST
            )

        data = serializer.validated_data
        food = Food.objects.get(id=data['food_id'])
        address = UserAddress.objects.get(id=data['address_id'])

        try:
            # The service handles the Order, Financial Ledger, and M-Pesa STK push
            order, mpesa_res = FoodOrderService.place_direct_order(
                user=request.user,
                food=food,
                address=address,
                quantity=data['quantity'],
                phone_number=data['phone_number'],
                note=data.get('note', '')
            )

            return self.send_response(
                success=True,
                message="Order placed. Check your phone for M-Pesa prompt.",
                data={
                    "order_id": order.order_id,
                    "total": str(order.total_amount),
                    "mpesa": mpesa_res
                },
                status_code=status.HTTP_201_CREATED
            )

        except Exception as e:
            return self.send_response(
                success=False,
                message="Payment initiation failed.",
                data={"detail": str(e)},
                status_code=status.HTTP_400_BAD_REQUEST
            )


class BusBookingOrderView(BaseAPIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        bookings = BusBookingOrder.objects.filter(customer=request.user).select_related(
            'trip', 'pickup_point', 'dropoff_point'
        ).prefetch_related('booking_seats__seat').order_by('-created_at')
        serializer = BusBookingOrderSerializer(bookings, many=True)
        return self.send_response(success=True, message="Bus bookings retrieved", data=serializer.data)

    def post(self, request):
        serializer = BusBookingCreateSerializer(data=request.data, context={'request': request})
        if not serializer.is_valid():
            return self.send_response(
                success=False,
                message="Validation failed.",
                data=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        try:
            with transaction.atomic():
                booking = serializer.save()

                site_commission = FinanceService.get_commission_amount('BUS', booking.total_amount)
                owner_net = booking.total_amount - site_commission
                if owner_net < Decimal('0.00'):
                    owner_net = Decimal('0.00')

                BusFinancialTransaction.objects.create(
                    booking=booking,
                    site_commission_from_owner=site_commission,
                    total_amount=booking.total_amount,
                    owner_net_payout=owner_net,
                )

                mpesa_response = MpesaService.initiate_stk_push(
                    phone=booking.passenger_phone,
                    amount=booking.total_amount,
                    order_id=booking.booking_id,
                )

                BusBookingMpesaPayment.objects.create(
                    booking=booking,
                    merchant_request_id=mpesa_response.get('MerchantRequestID'),
                    checkout_request_id=mpesa_response.get('CheckoutRequestID'),
                    amount=booking.total_amount,
                    phone_number=MpesaService.normalize_phone(booking.passenger_phone),
                    raw_callback_data={"status": "PENDING_CALLBACK"},
                )

            response_serializer = BusBookingOrderSerializer(booking)
            return self.send_response(
                success=True,
                message="Bus booking created successfully.",
                data={
                    "booking": response_serializer.data,
                    "mpesa": mpesa_response,
                },
                status_code=status.HTTP_201_CREATED,
            )
        except Exception as e:
            return self.send_response(
                success=False,
                message="Booking or payment initiation failed.",
                data={"detail": str(e)},
                status_code=status.HTTP_400_BAD_REQUEST,
            )


class CancelOrderRefundView(BaseAPIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        serializer = CancelOrderRefundSerializer(data=request.data)
        if not serializer.is_valid():
            return self.send_response(
                success=False,
                message="Validation failed.",
                data=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        data = serializer.validated_data
        order_type = data['order_type']
        order_id = data['order_id']
        reason = data.get('reason', '')

        model_map = {
            'ECOMMERCE': (EcommerceOrder, 'order_id', 'status', 'CANCELLED'),
            'RESTAURANT': (ResturantOrder, 'order_id', 'status', 'CANCELLED'),
            'BUS': (BusBookingOrder, 'booking_id', 'status', 'CANCELLED'),
            'HOTEL': (HotelBookingOrder, 'booking_id', 'status', 'CANCELLED'),
        }

        model_class, id_field, status_field, cancelled_value = model_map[order_type]
        order_obj = get_object_or_404(model_class, **{id_field: order_id})

        if order_type in ('ECOMMERCE', 'RESTAURANT', 'HOTEL'):
            owner_user = order_obj.merchant.user
        else:
            owner_user = order_obj.trip.merchant.user

        is_customer = request.user == order_obj.customer
        is_owner = request.user == owner_user

        if not (is_customer or is_owner):
            return self.send_response(
                success=False,
                message="You are not allowed to cancel this order.",
                status_code=status.HTTP_403_FORBIDDEN,
            )

        current_status = getattr(order_obj, status_field)
        if current_status in ('DELIVERED', 'COMPLETED'):
            return self.send_response(
                success=False,
                message="Completed orders cannot be cancelled.",
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        cancelled_by = OrderRefund.CancelledBy.CUSTOMER if is_customer else OrderRefund.CancelledBy.OWNER

        with transaction.atomic():
            setattr(order_obj, status_field, cancelled_value)
            order_obj.save(update_fields=[status_field])

            refund_amount = order_obj.total_amount if getattr(order_obj, 'is_paid', False) else Decimal('0.00')
            refund_status = (
                OrderRefund.RefundStatus.COMPLETED
                if refund_amount > Decimal('0.00')
                else OrderRefund.RefundStatus.NOT_REQUIRED
            )

            refund_defaults = {
                'order_type': order_type,
                'cancelled_by': cancelled_by,
                'requested_by': request.user,
                'refund_amount': refund_amount,
                'status': refund_status,
                'reason': reason,
            }

            filter_kwargs = {}
            if order_type == 'ECOMMERCE':
                filter_kwargs['ecommerce_order'] = order_obj
            elif order_type == 'RESTAURANT':
                filter_kwargs['resturant_order'] = order_obj
            elif order_type == 'BUS':
                filter_kwargs['bus_booking_order'] = order_obj
            else:
                filter_kwargs['hotel_booking_order'] = order_obj

            refund_obj, _ = OrderRefund.objects.get_or_create(**filter_kwargs, defaults=refund_defaults)

            if getattr(order_obj, 'is_paid', False) and refund_amount > Decimal('0.00'):
                order_obj.is_paid = False
                order_obj.save(update_fields=['is_paid'])

        return self.send_response(
            success=True,
            message="Order cancelled and refund processed.",
            data={
                'order_type': order_type,
                'order_id': order_id,
                'cancelled_by': cancelled_by,
                'refund_id': refund_obj.refund_id,
                'refund_amount': str(refund_obj.refund_amount),
                'refund_status': refund_obj.status,
            },
            status_code=status.HTTP_200_OK,
        )


class MpesaCallbackView(BaseAPIView):
    permission_classes = [] 

    def get(self, request):
        return self.send_response(success=True, message="Mpesa callback endpoint - use POST for callbacks")

    def post(self, request):
        def extract_mpesa_receipt(callback_payload):
            callback_metadata = callback_payload.get('CallbackMetadata', {})
            items = callback_metadata.get('Item', [])
            for item in items:
                if item.get('Name') == 'MpesaReceiptNumber':
                    return item.get('Value')
            return None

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

        resturant_payment = None
        if not payment:
            resturant_payment = ResturantMpesaPayment.objects.filter(
                merchant_request_id=stk_callback.get('MerchantRequestID'),
                checkout_request_id=stk_callback.get('CheckoutRequestID')
            ).first()

        bus_booking_payment = None
        hotel_booking_payment = None
        if not payment and not resturant_payment:
            bus_booking_payment = BusBookingMpesaPayment.objects.filter(
                merchant_request_id=stk_callback.get('MerchantRequestID'),
                checkout_request_id=stk_callback.get('CheckoutRequestID')
            ).first()

        if not payment and not resturant_payment and not bus_booking_payment:
            hotel_booking_payment = HotelBookingMpesaPayment.objects.filter(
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
                payment.mpesa_receipt_number = extract_mpesa_receipt(stk_callback)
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
                # Send confirmation email
                send_order_confirmation_email(payment.order, 'ecommerce')
            else:
                payment.is_successful = False
                payment.order.status = 'CANCELLED'
                payment.order.save()
            payment.save()

        elif resturant_payment:
            resturant_payment.raw_callback_data = stk_callback
            if result_code == '0':
                if resturant_payment.is_successful and resturant_payment.order.is_paid:
                    resturant_payment.save(update_fields=['raw_callback_data'])
                    return self.send_response(success=True, message="Callback already processed")

                resturant_payment.is_successful = True
                resturant_payment.mpesa_receipt_number = extract_mpesa_receipt(stk_callback)
                resturant_payment.order.is_paid = True
                resturant_payment.order.status = 'CONFIRMED'
                resturant_payment.order.save()
                # Send confirmation email
                send_order_confirmation_email(resturant_payment.order, 'restaurant')
            else:
                resturant_payment.is_successful = False
                resturant_payment.order.status = 'CANCELLED'
                resturant_payment.order.save()
            resturant_payment.save()

        elif bus_booking_payment:
            bus_booking_payment.raw_callback_data = stk_callback
            if result_code == '0':
                if bus_booking_payment.is_successful and bus_booking_payment.booking.is_paid:
                    bus_booking_payment.save(update_fields=['raw_callback_data'])
                    return self.send_response(success=True, message="Callback already processed")

                bus_booking_payment.is_successful = True
                bus_booking_payment.mpesa_receipt_number = extract_mpesa_receipt(stk_callback)
                bus_booking_payment.booking.is_paid = True
                bus_booking_payment.booking.status = 'CONFIRMED'
                bus_booking_payment.booking.save()
                # Send confirmation email
                send_order_confirmation_email(bus_booking_payment.booking, 'bus')
            else:
                bus_booking_payment.is_successful = False
                bus_booking_payment.booking.status = 'CANCELLED'
                bus_booking_payment.booking.save()
            bus_booking_payment.save()

        elif hotel_booking_payment:
            hotel_booking_payment.raw_callback_data = stk_callback
            if result_code == '0':
                if hotel_booking_payment.is_successful and hotel_booking_payment.booking.is_paid:
                    hotel_booking_payment.save(update_fields=['raw_callback_data'])
                    return self.send_response(success=True, message="Callback already processed")

                hotel_booking_payment.is_successful = True
                hotel_booking_payment.mpesa_receipt_number = extract_mpesa_receipt(stk_callback)
                hotel_booking_payment.booking.is_paid = True
                hotel_booking_payment.booking.status = 'CONFIRMED'
                hotel_booking_payment.booking.save()
                # Send confirmation email
                send_order_confirmation_email(hotel_booking_payment.booking, 'hotel')
            else:
                hotel_booking_payment.is_successful = False
                hotel_booking_payment.booking.status = 'CANCELLED'
                hotel_booking_payment.booking.save()
            hotel_booking_payment.save()

        return self.send_response(success=True, message="Callback processed")





class MerchantOrderListView(BaseAPIView):
    """
    Returns a paginated list of orders belonging to the authenticated merchant.
    Filters: ?status=PENDING&order_id=ORD-&is_paid=true
    """
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = StandardResultsSetPagination

    def get(self, request):
        user = request.user
        
        # Ensure user is a merchant
        if not hasattr(user, 'merchant_profile'):
            return self.send_response(success=False, message="Merchant profile not found", status_code=403)

        merchant = user.merchant_profile
        # Filter for ecommerce orders only
        orders = EcommerceOrder.objects.filter(merchant=merchant).order_by('-created_at')

        # --- Filtering Logic ---
        status_filter = request.query_params.get('status')
        if status_filter:
            orders = orders.filter(status=status_filter.upper())

        order_id_filter = request.query_params.get('order_id')
        if order_id_filter:
            orders = orders.filter(order_id__icontains=order_id_filter)

        is_paid_filter = request.query_params.get('is_paid')
        if is_paid_filter:
            is_paid_bool = is_paid_filter.lower() == 'true'
            orders = orders.filter(is_paid=is_paid_bool)

        # --- Pagination ---
        paginator = self.pagination_class()
        page = paginator.paginate_queryset(orders, request)
        
        serializer = MerchantOrderSerializer(page, many=True, context={'request': request})
        
        return self.send_response(
            success=True, 
            message="Orders retrieved successfully", 
            data=paginator.get_paginated_response(serializer.data).data
        )

class MerchantOrderDetailView(BaseAPIView):
    """
    Retrieves full details of a specific order for the merchant.
    """
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, order_id):
        user = request.user
        merchant = get_object_or_404(MerchantProfile, user=user)
        
        # Get order and verify it belongs to this merchant
        order = get_object_or_404(EcommerceOrder, order_id=order_id, merchant=merchant)
        
        serializer = MerchantOrderDetailSerializer(order)
        return self.send_response(success=True, message="Order details retrieved", data=serializer.data)

    def patch(self, request, order_id):
        """
        Allows merchant to update order status (e.g., Change PENDING to PROCESSING)
        """
        user = request.user
        merchant = get_object_or_404(MerchantProfile, user=user)
        order = get_object_or_404(EcommerceOrder, order_id=order_id, merchant=merchant)
        
        new_status = request.data.get('status')
        if new_status in EcommerceOrder.OrderStatus.values:
            order.status = new_status
            order.save()
            return self.send_response(success=True, message=f"Order status updated to {new_status}")
        
        return self.send_response(success=False, message="Invalid status provided", status_code=400)




# ============ TEST CALLBACK - Remove in Production ============
from django.views.decorators.http import require_http_methods
from django.views.decorators.csrf import csrf_exempt
from django.http import JsonResponse

@csrf_exempt
@require_http_methods(["GET"])
@csrf_exempt
@require_http_methods(["GET"])
def test_mpesa_callback(request):
    """
    Manual test endpoint for simulating Safaricom callbacks.
    Usage: GET /api/orders/test-callback/?merchant_req=ID&checkout_req=ID&success=true
    """
    def extract_mpesa_receipt(callback_payload):
        callback_metadata = callback_payload.get('CallbackMetadata', {})
        items = callback_metadata.get('Item', [])
        for item in items:
            if item.get('Name') == 'MpesaReceiptNumber':
                return item.get('Value')
        return 'TEST123456' # Fallback for test

    merchant_req = request.GET.get('merchant_req', '')
    checkout_req = request.GET.get('checkout_req', '')
    is_success = request.GET.get('success', 'true').lower() == 'true'
    
    if not merchant_req or not checkout_req:
        return JsonResponse({'error': 'merchant_req and checkout_req required'}, status=400)
    
    result_code = '0' if is_success else '1'
    
    stk_callback = {
        'MerchantRequestID': merchant_req,
        'CheckoutRequestID': checkout_req,
        'ResultCode': result_code,
        'ResultDesc': 'The service request has been initiated successfully' if is_success else 'Rejected',
        'CallbackMetadata': {
            'Item': [
                {'Name': 'Amount', 'Value': 100},
                {'Name': 'MpesaReceiptNumber', 'Value': 'TEST123456'},
                {'Name': 'PhoneNumber', 'Value': 254711999999},
            ]
        } if is_success else {}
    }
    
    # Imports for models and email utility
    from .models import MpesaPayment, ResturantMpesaPayment, BusBookingMpesaPayment, HotelBookingMpesaPayment
    from .utils import send_order_confirmation_email # Adjust import path as needed

    payment = MpesaPayment.objects.filter(
        merchant_request_id=merchant_req,
        checkout_request_id=checkout_req
    ).first()
    
    resturant_payment = None
    if not payment:
        resturant_payment = ResturantMpesaPayment.objects.filter(
            merchant_request_id=merchant_req,
            checkout_request_id=checkout_req
        ).first()
    
    bus_booking_payment = None
    if not payment and not resturant_payment:
        bus_booking_payment = BusBookingMpesaPayment.objects.filter(
            merchant_request_id=merchant_req,
            checkout_request_id=checkout_req
        ).first()

    hotel_booking_payment = None
    if not payment and not resturant_payment and not bus_booking_payment:
        hotel_booking_payment = HotelBookingMpesaPayment.objects.filter(
            merchant_request_id=merchant_req, # Added merchant_req check to match your main view
            checkout_request_id=checkout_req
        ).first()

    response_data = {'processed': False, 'type': None, 'mail_sent': False}
    
    if payment:
        response_data['type'] = 'ecommerce'
        payment.raw_callback_data = stk_callback
        if result_code == '0':
            payment.is_successful = True
            payment.mpesa_receipt_number = extract_mpesa_receipt(stk_callback)
            payment.order.is_paid = True
            payment.order.status = 'CONFIRMED'
            payment.order.save()
            
            # Stock Reduction Logic
            for order_item in payment.order.items.all():
                if order_item.variant:
                    order_item.variant.stock -= order_item.quantity
                    order_item.variant.save()
                elif order_item.product:
                    order_item.product.total_stock -= order_item.quantity
                    order_item.product.save()
            
            send_order_confirmation_email(payment.order, 'ecommerce')
            response_data['mail_sent'] = True
        else:
            payment.is_successful = False
            payment.order.status = 'CANCELLED'
            payment.order.save()
        payment.save()
        response_data['processed'] = True
        response_data['order_id'] = payment.order.order_id
        response_data['status'] = payment.order.status
    
    elif resturant_payment:
        response_data['type'] = 'restaurant'
        resturant_payment.raw_callback_data = stk_callback
        if result_code == '0':
            resturant_payment.is_successful = True
            resturant_payment.mpesa_receipt_number = extract_mpesa_receipt(stk_callback)
            resturant_payment.order.is_paid = True
            resturant_payment.order.status = 'CONFIRMED'
            resturant_payment.order.save()
            
            send_order_confirmation_email(resturant_payment.order, 'restaurant')
            response_data['mail_sent'] = True
        else:
            resturant_payment.is_successful = False
            resturant_payment.order.status = 'CANCELLED'
            resturant_payment.order.save()
        resturant_payment.save()
        response_data['processed'] = True
        response_data['order_id'] = resturant_payment.order.order_id
        response_data['status'] = resturant_payment.order.status

    elif bus_booking_payment:
        response_data['type'] = 'bus'
        bus_booking_payment.raw_callback_data = stk_callback
        if result_code == '0':
            bus_booking_payment.is_successful = True
            bus_booking_payment.mpesa_receipt_number = extract_mpesa_receipt(stk_callback)
            bus_booking_payment.booking.is_paid = True
            bus_booking_payment.booking.status = 'CONFIRMED'
            bus_booking_payment.booking.save()
            
            send_order_confirmation_email(bus_booking_payment.booking, 'bus')
            response_data['mail_sent'] = True
        else:
            bus_booking_payment.is_successful = False
            bus_booking_payment.booking.status = 'CANCELLED'
            bus_booking_payment.booking.save()
        bus_booking_payment.save()
        response_data['processed'] = True
        response_data['order_id'] = bus_booking_payment.booking.booking_id
        response_data['status'] = bus_booking_payment.booking.status

    elif hotel_booking_payment:
        response_data['type'] = 'hotel'
        hotel_booking_payment.raw_callback_data = stk_callback
        if result_code == '0':
            hotel_booking_payment.is_successful = True
            hotel_booking_payment.mpesa_receipt_number = extract_mpesa_receipt(stk_callback)
            hotel_booking_payment.booking.is_paid = True
            hotel_booking_payment.booking.status = 'CONFIRMED'
            hotel_booking_payment.booking.save()
            
            send_order_confirmation_email(hotel_booking_payment.booking, 'hotel')
            response_data['mail_sent'] = True
        else:
            hotel_booking_payment.is_successful = False
            hotel_booking_payment.booking.status = 'CANCELLED'
            hotel_booking_payment.booking.save()
        hotel_booking_payment.save()
        response_data['processed'] = True
        response_data['order_id'] = hotel_booking_payment.booking.booking_id
        response_data['status'] = hotel_booking_payment.booking.status
    
    else:
        return JsonResponse({'error': 'Payment not found'}, status=404)
    
    return JsonResponse(response_data)

# ==================== Hotel Booking Views ====================

class HotelBookingAvailabilityView(BaseAPIView):
    """Check room availability and pricing for a hotel during specific dates."""
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        """
        POST /api/hotel/availability/
        {
            "merchant_id": "uuid",
            "check_in_date": "2026-03-26",
            "check_out_date": "2026-03-27"
        }
        """
        serializer = HotelBookingAvailabilitySerializer(data=request.data)
        if not serializer.is_valid():
            return self.send_response(
                success=False, 
                message="Invalid data", 
                data=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST
            )

        try:
            from hotel_app.utils import get_available_categories_and_prices
            
            merchant_id = serializer.validated_data['merchant_id']
            check_in_date = serializer.validated_data['check_in_date']
            check_out_date = serializer.validated_data['check_out_date']
            
            # Get hotel merchant
            merchant = get_object_or_404(
                MerchantProfile,
                id=merchant_id,
                merchant_type='HOTEL'
            )
            
            # Get available categories with pricing
            available_categories = get_available_categories_and_prices(
                merchant_id,
                check_in_date,
                check_out_date
            )
            
            return self.send_response(
                success=True,
                message="Availability retrieved successfully",
                data={
                    'hotel': {
                        'id': str(merchant.id),
                        'name': merchant.shop_name,
                        'logo': request.build_absolute_uri(merchant.logo.url) if merchant.logo else None,
                    },
                    'check_in_date': check_in_date,
                    'check_out_date': check_out_date,
                    'available_categories': available_categories
                }
            )
        except Exception as e:
            return self.send_response(
                success=False,
                message=str(e),
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class HotelBookingCreateView(BaseAPIView):
    """Create a new hotel booking order."""
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        """
        POST /api/hotel/bookings/create/
        {
            "merchant_id": "uuid",
            "check_in_date": "2026-03-26",
            "check_out_date": "2026-03-27",
            "guest_name": "John Doe",
            "guest_phone": "+254712345678",
            "guest_email": "john@example.com",
            "number_of_guests": 2,
            "special_requests": "Late checkout preferred",
            "room_bookings": [
                {"category_id": "uuid", "quantity": 1},
                {"category_id": "uuid", "quantity": 2}
            ]
        }
        """
        user = request.user
        serializer = HotelBookingCreateSerializer(data=request.data)
        
        if not serializer.is_valid():
            return self.send_response(
                success=False,
                message="Invalid data",
                data=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST
            )

        try:
            from hotel_app.utils import (
                get_available_rooms_by_category, 
                calculate_booking_cost,
                get_date_range,
                reserve_rooms,
            )
            from hotel_app.models import RoomCategory
            from .utils import calculate_hotel_commission, create_hotel_financial_transaction
            
            validated_data = serializer.validated_data
            merchant_id = validated_data['merchant_id']
            check_in_date = validated_data['check_in_date']
            check_out_date = validated_data['check_out_date']
            room_bookings = validated_data['room_bookings']
            
            # Verify hotel merchant exists
            merchant = get_object_or_404(
                MerchantProfile,
                id=merchant_id,
                merchant_type='HOTEL'
            )
            
            # Atomic transaction for creating booking
            with transaction.atomic():
                # Calculate total cost
                subtotal = Decimal('0.00')
                booking_items_data = []
                
                for room_booking in room_bookings:
                    category_id = room_booking['category_id']
                    quantity = int(room_booking['quantity'])
                    
                    # Verify category belongs to hotel
                    category = get_object_or_404(
                        RoomCategory,
                        id=category_id,
                        merchant=merchant
                    )
                    
                    # Calculate cost
                    cost_info = calculate_booking_cost(
                        category_id,
                        quantity,
                        check_in_date,
                        check_out_date
                    )
                    
                    subtotal += cost_info['subtotal']
                    booking_items_data.append({
                        'category': category,
                        'quantity': quantity,
                        'cost_info': cost_info
                    })
                
                # Calculate commission
                commission_data = calculate_hotel_commission(subtotal)
                total_amount = subtotal
                
                # Create booking order
                booking = HotelBookingOrder.objects.create(
                    customer=user,
                    merchant=merchant,
                    check_in_date=check_in_date,
                    check_out_date=check_out_date,
                    number_of_nights=(check_out_date - check_in_date).days,
                    number_of_guests=validated_data['number_of_guests'],
                    guest_name=validated_data['guest_name'],
                    guest_phone=validated_data['guest_phone'],
                    guest_email=validated_data.get('guest_email', ''),
                    special_requests=validated_data.get('special_requests', ''),
                    subtotal=subtotal,
                    total_amount=total_amount
                )
                
                # Create booking items with room assignment
                for item_data in booking_items_data:
                    category = item_data['category']
                    quantity = item_data['quantity']
                    cost_info = item_data['cost_info']
                    
                    # Get available rooms (system assigns rooms automatically)
                    try:
                        available_room_ids = get_available_rooms_by_category(
                            merchant_id,
                            category.id,
                            check_in_date,
                            check_out_date,
                            quantity
                        )
                    except ValueError as e:
                        return self.send_response(
                            success=False,
                            message=str(e),
                            status_code=status.HTTP_400_BAD_REQUEST
                        )
                    
                    # Create order item for first assigned room
                    for i, room_id in enumerate(available_room_ids):
                        from hotel_app.models import Room
                        room = Room.objects.get(id=room_id)
                        
                        HotelBookingOrderItem.objects.create(
                            booking=booking,
                            room_category=category,
                            assigned_room=room,
                            quantity=1,
                            nightly_rate=cost_info['nightly_rate'],
                            number_of_nights=cost_info['number_of_nights'],
                            subtotal=cost_info['nightly_rate'] * cost_info['number_of_nights']
                        )
                
                # Create financial transaction
                create_hotel_financial_transaction(booking)

                # Reserve assigned rooms for the booked date range
                reserved_room_ids = [
                    item.assigned_room_id for item in booking.booking_items.all()
                    if item.assigned_room_id
                ]
                if reserved_room_ids:
                    reserve_rooms(reserved_room_ids, check_in_date, check_out_date)

                # Initiate M-Pesa payment for hotel booking
                mpesa_response = MpesaService.initiate_stk_push(
                    phone=validated_data['guest_phone'],
                    amount=booking.total_amount,
                    order_id=booking.booking_id,
                )
                HotelBookingMpesaPayment.objects.create(
                    booking=booking,
                    merchant_request_id=mpesa_response.get('MerchantRequestID'),
                    checkout_request_id=mpesa_response.get('CheckoutRequestID'),
                    amount=booking.total_amount,
                    phone_number=MpesaService.normalize_phone(validated_data['guest_phone']),
                    raw_callback_data={"status": "PENDING_CALLBACK"},
                )

                booking_serializer = HotelBookingOrderSerializer(booking, context={'request': request})
                return self.send_response(
                    success=True,
                    message="Booking created successfully. Complete payment via M-Pesa prompt.",
                    data={
                        'booking': booking_serializer.data,
                        'mpesa': mpesa_response,
                    },
                    status_code=status.HTTP_201_CREATED
                )
                
        except Exception as e:
            import traceback
            traceback.print_exc()
            return self.send_response(
                success=False,
                message=f"Booking creation failed: {str(e)}",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class HotelBookingListView(BaseAPIView):
    """List hotel bookings for the authenticated user."""
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = StandardResultsSetPagination

    def get(self, request):
        """GET /api/hotel/bookings/"""
        user = request.user
        bookings = HotelBookingOrder.objects.filter(customer=user).select_related(
            'merchant'
        ).prefetch_related('booking_items').order_by('-created_at')
        
        paginator = self.pagination_class()
        paginated_bookings = paginator.paginate_queryset(bookings, request)
        
        serializer = HotelBookingListSerializer(paginated_bookings, many=True)
        return paginator.get_paginated_response(serializer.data)


class HotelBookingDetailView(BaseAPIView):
    """Get details of a specific hotel booking."""
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, booking_id):
        """GET /api/hotel/bookings/{booking_id}/"""
        user = request.user
        
        booking = get_object_or_404(
            HotelBookingOrder,
            booking_id=booking_id,
            customer=user
        )
        
        serializer = HotelBookingOrderSerializer(booking)
        return self.send_response(
            success=True,
            message="Booking retrieved successfully",
            data=serializer.data
        )


class HotelBookingCancelView(BaseAPIView):
    """Cancel a hotel booking."""
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, booking_id):
        """POST /api/hotel/bookings/{booking_id}/cancel/"""
        user = request.user
        
        booking = get_object_or_404(
            HotelBookingOrder,
            booking_id=booking_id,
            customer=user
        )
        
        # Only allow cancellation if not completed or already cancelled
        if booking.status in ['COMPLETED', 'CANCELLED']:
            return self.send_response(
                success=False,
                message=f"Cannot cancel booking with status {booking.status}",
                status_code=status.HTTP_400_BAD_REQUEST
            )
        
        try:
            with transaction.atomic():
                from hotel_app.utils import release_room_reservation
                
                # Get assigned rooms
                booking_items = booking.booking_items.all()
                room_ids = [item.assigned_room_id for item in booking_items if item.assigned_room_id]
                
                # Release rooms
                if room_ids:
                    release_room_reservation(
                        room_ids,
                        booking.check_in_date,
                        booking.check_out_date
                    )
                
                # Update booking status
                booking.status = 'CANCELLED'
                booking.save()
                
                # Create refund record if payment was made
                if booking.is_paid:
                    from .models import OrderRefund
                    OrderRefund.objects.create(
                        order_type='HOTEL',
                        cancelled_by='CUSTOMER',
                        requested_by=user,
                        hotel_booking_order=booking,
                        refund_amount=booking.total_amount,
                        reason=request.data.get('reason', 'Customer cancellation')
                    )
                
                serializer = HotelBookingOrderSerializer(booking)
                return self.send_response(
                    success=True,
                    message="Booking cancelled successfully",
                    data=serializer.data
                )
                
        except Exception as e:
            return self.send_response(
                success=False,
                message=f"Cancellation failed: {str(e)}",
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR
            )