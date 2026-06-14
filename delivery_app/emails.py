import logging
from django.conf import settings
from django.core.mail import send_mass_mail
from django.template.loader import render_to_string

logger = logging.getLogger(__name__)


def _get_order_details(task):
    """Extract common order details from a delivery task."""
    order = task.order
    order_id = getattr(order, 'order_id', 'N/A')
    total_amount = getattr(order, 'total_amount', 'N/A')

    customer = getattr(order, 'customer', None)
    customer_name = getattr(customer, 'full_name', None) or getattr(customer, 'email', 'Customer')
    customer_email = getattr(customer, 'email', None)

    merchant = getattr(order, 'merchant', None)
    merchant_name = getattr(merchant, 'shop_name', 'Merchant')
    merchant_email = getattr(merchant, 'user', None)
    merchant_email = getattr(merchant_email, 'email', None) if merchant_email else None

    courier = task.courier
    courier_name = getattr(courier, 'full_name', None) or getattr(courier, 'email', 'Courier')
    courier_email = getattr(courier, 'email', None)

    return {
        'order_id': order_id,
        'total_amount': total_amount,
        'customer_name': customer_name,
        'customer_email': customer_email,
        'merchant_name': merchant_name,
        'merchant_email': merchant_email,
        'courier_name': courier_name,
        'courier_email': courier_email,
        'pickup_address': task.pickup_address,
        'destination_address': task.destination_address,
        'task_id': task.task_id,
    }


def send_pickup_emails(task):
    """
    Send emails when courier picks up the order (PICKED_UP status).
    Notifies: Customer, Merchant, Delivery Person.
    """
    details = _get_order_details(task)
    from_email = settings.DEFAULT_FROM_EMAIL
    messages = []

    # --- Customer Email ---
    if details['customer_email']:
        subject = f"Your Order {details['order_id']} is On the Way!"
        body = (
            f"Hi {details['customer_name']},\n\n"
            f"Great news! Your order {details['order_id']} has been picked up by "
            f"{details['courier_name']} and is on its way to you.\n\n"
            f"Delivery Address: {details['destination_address']}\n\n"
            f"Thank you for your patience!\n"
             f"— Ahmedy Team"
        )
        messages.append((subject, body, from_email, [details['customer_email']]))

    # --- Merchant Email ---
    if details['merchant_email']:
        subject = f"Order {details['order_id']} Picked Up"
        body = (
            f"Hi {details['merchant_name']},\n\n"
            f"Order {details['order_id']} has been successfully picked up by "
            f"courier {details['courier_name']}.\n\n"
            f"The order is now en route to the customer.\n\n"
            f"— Ahmedy Team"
        )
        messages.append((subject, body, from_email, [details['merchant_email']]))

    # --- Courier Email ---
    if details['courier_email']:
        subject = f"Pickup Confirmed – Order {details['order_id']}"
        body = (
            f"Hi {details['courier_name']},\n\n"
            f"You have successfully picked up order {details['order_id']} "
            f"from {details['merchant_name']}.\n\n"
            f"Please deliver it to: {details['destination_address']}\n\n"
            f"Safe travels!\n"
            f"— Ahmedy Team"
        )
        messages.append((subject, body, from_email, [details['courier_email']]))

    _send_emails(messages)


def send_delivery_emails(task):
    """
    Send emails when the order is delivered (DELIVERED status).
    Notifies: Customer, Merchant, Delivery Person.
    """
    details = _get_order_details(task)
    from_email = settings.DEFAULT_FROM_EMAIL
    messages = []

    # --- Customer Email ---
    if details['customer_email']:
        subject = f"Your Order {details['order_id']} Has Been Delivered!"
        body = (
            f"Hi {details['customer_name']},\n\n"
            f"Your order {details['order_id']} has been delivered successfully.\n\n"
            f"Order Total: {details['total_amount']}\n"
            f"Delivered by: {details['courier_name']}\n\n"
            f"We hope you enjoy your purchase! If you have any issues, "
            f"please don't hesitate to contact us.\n\n"
            f"— Ahmedy Team"
        )
        messages.append((subject, body, from_email, [details['customer_email']]))

    # --- Merchant Email ---
    if details['merchant_email']:
        subject = f"Order {details['order_id']} Delivered Successfully"
        body = (
            f"Hi {details['merchant_name']},\n\n"
            f"Order {details['order_id']} has been delivered to the customer by "
            f"courier {details['courier_name']}.\n\n"
            f"Order Total: {details['total_amount']}\n\n"
            f"Thank you for your service!\n"
            f"— Ahmedy Team"
        )
        messages.append((subject, body, from_email, [details['merchant_email']]))

    # --- Courier Email ---
    if details['courier_email']:
        subject = f"Delivery Completed – Order {details['order_id']}"
        body = (
            f"Hi {details['courier_name']},\n\n"
            f"You have successfully delivered order {details['order_id']}.\n\n"
            f"Earnings for this delivery: ৳{task.delivery_boy_fee}\n\n"
            f"Great job! Keep up the good work.\n"
            f"— Ahmedy Team"
        )
        messages.append((subject, body, from_email, [details['courier_email']]))

    _send_emails(messages)


def _send_emails(messages):
    """Send all emails using send_mass_mail, with error handling."""
    if not messages:
        return

    try:
        send_mass_mail(tuple(messages), fail_silently=False)
        logger.info(f"Delivery emails sent successfully ({len(messages)} messages)")
    except Exception as e:
        # Log the error but don't break the API response
        logger.error(f"Failed to send delivery emails: {e}")
