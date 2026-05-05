
from rest_framework.response import Response
from rest_framework import status, permissions
from django.shortcuts import get_object_or_404
from rest_framework.views import APIView
from rest_framework.pagination import PageNumberPagination
from django.db.models import Q
from decimal import Decimal
from django.utils.timezone import now
from site_comission.models import CommissionConfig
import io
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib import colors
from reportlab.lib.units import inch
from django.core.mail import EmailMessage
from django.conf import settings
from django.template.loader import render_to_string

class StandardResultsSetPagination(PageNumberPagination):
    page_size = 10                  # Default products per page
    page_size_query_param = 'page_size'
    max_page_size = 100

# class BaseAPIView(APIView):
#     """
#     Standardized response helper to keep code DRY and consistent.
#     """
#     def send_response(self, success=True, message="", data=None, status_code=status.HTTP_200_OK):
#         return Response({
#             "success": success,
#             "message": message,
#             "data": data
#         }, status=status_code)


class BaseAPIView(APIView):
    def send_response(self, success=True, message="", data=None, status_code=status.HTTP_200_OK):
        return Response({
            "success": success,
            "message": message,
            "results": data if success else None,
            "errors": data if not success else None
        }, status=status_code)


# ==================== Hotel Booking Commission Functions ====================

def get_hotel_commission_config():
    """
    Retrieve the commission configuration for hotel bookings.
    Try 'HOTEL' first, then fallback to default.
    """
    try:
        return CommissionConfig.objects.get(
            target=CommissionConfig.TargetType.MERCHANT_HOTEL,
            is_active=True,
        )
    except CommissionConfig.DoesNotExist:
        return None


def calculate_hotel_commission(total_amount, merchant_id=None):
    """
    Calculate commission for hotel booking based on CommissionConfig.
    
    Args:
        total_amount: Decimal - Total booking amount
        merchant_id: UUID - Optional merchant ID for merchant-specific commission
    
    Returns:
        {
            'total_amount': Decimal,
            'commission_amount': Decimal,
            'commission_percentage': Decimal,
            'merchant_net_payout': Decimal
        }
    """
    config = get_hotel_commission_config()
    
    if not config:
        commission_value = Decimal('10.00')
        commission_type = CommissionConfig.FeeType.PERCENTAGE
    else:
        commission_value = config.value or Decimal('0')
        commission_type = config.fee_type
    
    total_amount = Decimal(str(total_amount))
    
    if commission_type == CommissionConfig.FeeType.PERCENTAGE:
        commission_amount = (total_amount * commission_value) / 100
        commission_percentage = commission_value
    else:
        commission_amount = commission_value
        commission_percentage = Decimal('0.00')

    if commission_amount < Decimal('0.00'):
        commission_amount = Decimal('0.00')
    if commission_amount > total_amount:
        commission_amount = total_amount
    
    merchant_net_payout = total_amount - commission_amount
    
    return {
        'total_amount': total_amount,
        'commission_amount': commission_amount,
        'commission_percentage': commission_percentage,
        'merchant_net_payout': merchant_net_payout,
        'commission_type': commission_type,
    }


def create_hotel_financial_transaction(booking):
    """
    Create a financial transaction record for a hotel booking.
    This tracks commission and payouts.
    
    Args:
        booking: HotelBookingOrder instance
    
    Returns:
        HotelFinancialTransaction instance
    """
    from orders.models import HotelFinancialTransaction
    
    commission_data = calculate_hotel_commission(booking.total_amount)
    
    transaction = HotelFinancialTransaction.objects.create(
        booking=booking,
        total_booking_amount=booking.total_amount,
        site_commission_from_merchant=commission_data['commission_amount'],
        merchant_net_payout=commission_data['merchant_net_payout'],
        commission_percentage=commission_data['commission_percentage']
    )
    
    return transaction





def generate_order_pdf(order, order_type='ecommerce'):
    """
    Generate a PDF for the order details.
    
    Args:
        order: Order instance (EcommerceOrder, ResturantOrder, etc.)
        order_type: Type of order ('ecommerce', 'restaurant', 'hotel', 'bus')
    
    Returns:
        BytesIO buffer containing the PDF
    """
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter)
    styles = getSampleStyleSheet()
    story = []
    
    # Title
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=16,
        spaceAfter=30,
    )
    
    if order_type == 'ecommerce':
        title = f"Ecommerce Order - {order.order_id}"
        customer = order.customer
        merchant = order.merchant
        items = order.items.all()
        total = order.total_amount
        delivery_fee = order.delivery_fee
        shipping_address = order.shipping_address
    elif order_type == 'restaurant':
        title = f"Restaurant Order - {order.order_id}"
        customer = order.customer
        merchant = order.merchant
        items = order.items.all()
        total = order.total_amount
        delivery_fee = order.delivery_fee
        shipping_address = order.delivery_address.full_address if order.delivery_address else "N/A"
    elif order_type == 'hotel':
        title = f"Hotel Booking - {order.booking_id}"
        customer = order.customer
        merchant = order.merchant
        items = order.booking_items.all()
        total = order.total_amount
        delivery_fee = Decimal('0.00')
        shipping_address = f"{order.guest_name}, {order.guest_email}, {order.guest_phone}"
    elif order_type == 'bus':
        title = f"Bus Booking - {order.booking_id}"
        customer = order.customer
        merchant = order.trip.merchant if order.trip else None
        items = order.booking_seats.all()
        total = order.total_amount
        delivery_fee = Decimal('0.00')
        shipping_address = f"{order.passenger_name}, {order.passenger_phone}"
    
    story.append(Paragraph(title, title_style))
    story.append(Spacer(1, 12))
    
    # Order Details
    story.append(Paragraph("Order Details", styles['Heading2']))
    order_data = [
        ["Order ID:", title.split(' - ')[1]],
        ["Customer:", f"{customer.first_name} {customer.last_name}"],
        ["Email:", customer.email],
        ["Phone:", customer.phone_number],
        ["Date:", order.created_at.strftime("%Y-%m-%d %H:%M:%S")],
    ]
    
    if merchant:
        order_data.append(["Merchant:", merchant.shop_name])
    
    order_data.extend([
        ["Total Amount:", f"${total}"],
        ["Delivery Fee:", f"${delivery_fee}"],
        ["Shipping Address:", shipping_address],
        ["Status:", order.status],
    ])
    
    order_table = Table(order_data, colWidths=[2*inch, 4*inch])
    order_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 12),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
        ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
        ('GRID', (0, 0), (-1, -1), 1, colors.black)
    ]))
    story.append(order_table)
    story.append(Spacer(1, 20))
    
    # Items
    story.append(Paragraph("Items", styles['Heading2']))
    if order_type in ['ecommerce', 'restaurant']:
        item_data = [["Item", "Quantity", "Price", "Total"]]
        for item in items:
            if order_type == 'ecommerce':
                item_name = item.product.name
                price = item.price_at_purchase
                qty = item.quantity
            else:  # restaurant
                item_name = item.food.name
                price = item.price_at_purchase
                qty = item.quantity
            
            item_data.append([
                item_name,
                str(qty),
                f"${price}",
                f"${price * qty}"
            ])
    elif order_type == 'hotel':
        item_data = [["Room Category", "Quantity", "Nightly Rate", "Nights", "Total"]]
        for item in items:
            item_data.append([
                item.room_category.name,
                str(item.quantity),
                f"${item.nightly_rate}",
                str(item.number_of_nights),
                f"${item.subtotal}"
            ])
    elif order_type == 'bus':
        item_data = [["Seat", "Price"]]
        for item in items:
            item_data.append([
                item.seat.seat_number,
                f"${order.amount_per_seat}"
            ])
    
    item_table = Table(item_data, colWidths=[2.5*inch, 1*inch, 1.5*inch, 1.5*inch] if len(item_data[0]) > 2 else [3*inch, 2*inch])
    item_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 10),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
        ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
        ('GRID', (0, 0), (-1, -1), 1, colors.black)
    ]))
    story.append(item_table)
    
    doc.build(story)
    buffer.seek(0)
    return buffer


def send_order_confirmation_email(order, order_type='ecommerce'):
    """
    Send order confirmation email with PDF attachment to customer and merchant.
    
    Args:
        order: Order instance
        order_type: Type of order ('ecommerce', 'restaurant', 'hotel', 'bus')
    """
    try:
        # Generate PDF
        pdf_buffer = generate_order_pdf(order, order_type)
        
        # Determine recipients
        customer_email = order.customer.email
        merchant_email = None
        
        if hasattr(order, 'merchant') and order.merchant:
            merchant_email = order.merchant.user.email
        elif hasattr(order, 'trip') and order.trip and order.trip.merchant:
            merchant_email = order.trip.merchant.user.email
        
        recipients = [customer_email]
        if merchant_email:
            recipients.append(merchant_email)
        
        # Email subject and body
        if order_type == 'ecommerce':
            subject = f"Ecommerce Order Confirmation - {order.order_id}"
            order_id = order.order_id
        elif order_type == 'restaurant':
            subject = f"Restaurant Order Confirmation - {order.order_id}"
            order_id = order.order_id
        elif order_type == 'hotel':
            subject = f"Hotel Booking Confirmation - {order.booking_id}"
            order_id = order.booking_id
        elif order_type == 'bus':
            subject = f"Bus Booking Confirmation - {order.booking_id}"
            order_id = order.booking_id
        
        # Create email
        email = EmailMessage(
            subject=subject,
            body=f"""
Dear Customer,

Your order has been successfully confirmed!

Order ID: {order_id}
Total Amount: ${order.total_amount if hasattr(order, 'total_amount') else order.total_amount}

Please find attached the detailed order confirmation PDF.

Thank you for choosing our service!

Best regards,
Your Service Team
            """,
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=recipients,
        )
        
        # Attach PDF
        email.attach(f'order_{order_id}.pdf', pdf_buffer.getvalue(), 'application/pdf')
        
        # Send email
        email.send(fail_silently=False)
        
        print(f"Order confirmation email sent for {order_id} to {recipients}")
        
    except Exception as e:
        print(f"Failed to send order confirmation email: {str(e)}")