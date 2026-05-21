# notifications/signals.py
import logging
from django.db.models.signals import post_save
from django.dispatch import receiver
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer

from orders.models import (
    EcommerceOrder, ResturantOrder, BusBookingOrder, HotelBookingOrder,
    MpesaPayment, ResturantMpesaPayment, BusBookingMpesaPayment, HotelBookingMpesaPayment
)
from .models import Notification, UserNotificationSettings
from .tasks import deliver_push_notification_task

logger = logging.getLogger(__name__)

def push_websocket_live(user_id, notification):
    """Instant UI update via Channels."""
    print(f"[WS-PUSH] Pushing notification to user_{user_id}_notifications")
    try:
        channel_layer = get_channel_layer()
        print(f"[WS-PUSH] Channel layer: {channel_layer}")
        if channel_layer is None:
            print("[WS-PUSH] ERROR: channel_layer is None! Check CHANNEL_LAYERS in settings.")
            return
        group_name = f"user_{user_id}_notifications"
        payload = {
            "type": "send_notification",
            "payload": {
                "id": str(notification.id),
                "notification_type": notification.notification_type,
                "title": notification.title,
                "message": notification.message,
                "data": notification.data,
                "is_read": notification.is_read,
                "created_at": notification.created_at.isoformat()
            }
        }
        print(f"[WS-PUSH] Sending to group '{group_name}': {payload}")
        async_to_sync(channel_layer.group_send)(group_name, payload)
        print(f"[WS-PUSH] Successfully sent to group '{group_name}'")
    except Exception as e:
        print(f"[WS-PUSH] ERROR sending websocket notification: {e}")
        import traceback
        traceback.print_exc()


@receiver(post_save, sender=EcommerceOrder)
@receiver(post_save, sender=ResturantOrder)
@receiver(post_save, sender=BusBookingOrder)
@receiver(post_save, sender=HotelBookingOrder)
def on_order_created(sender, instance, created, **kwargs):
    if created:
        order_id = getattr(instance, 'order_id', getattr(instance, 'booking_id', 'UNKNOWN'))
        customer = instance.customer
        total = str(instance.total_amount)
        
        # Get merchant user
        if hasattr(instance, 'merchant'):
            merchant_user = instance.merchant.user
        elif hasattr(instance, 'trip'):
            merchant_user = instance.trip.merchant.user
        else:
            merchant_user = None

        print(f"[SIGNAL] Creating customer notification for user {customer.id}")
        # 1. Notify the CUSTOMER
        Notification.objects.create(
            recipient=customer,
            notification_type='ORDER_UPDATE',
            title="Order Placed Successfully",
            message=f"Your order {order_id} has been placed. Awaiting payment.",
            data={
                "order_id": order_id,
                "role": "CUSTOMER",
                "total": total
            }
        )

        # 2. Notify the MERCHANT
        if merchant_user:
            print(f"[SIGNAL] Creating merchant notification for user {merchant_user.id}")
            Notification.objects.create(
                recipient=merchant_user,
                notification_type='ORDER_UPDATE',
                title="New Order Received",
                message=f"You have a new order {order_id} from {customer.full_name or customer.email}.",
                data={
                    "order_id": order_id,
                    "role": "MERCHANT",
                    "customer_name": customer.full_name
                }
            )


@receiver(post_save, sender=MpesaPayment)
@receiver(post_save, sender=ResturantMpesaPayment)
@receiver(post_save, sender=BusBookingMpesaPayment)
@receiver(post_save, sender=HotelBookingMpesaPayment)
def notify_payment_success(sender, instance, **kwargs):
    print(f"[SIGNAL] notify_payment_success fired! is_successful={instance.is_successful}")
    if instance.is_successful:
        order = getattr(instance, 'order', getattr(instance, 'booking', None))
        if not order:
            return
            
        order_id = getattr(order, 'order_id', getattr(order, 'booking_id', 'UNKNOWN'))
        customer = order.customer
        
        if hasattr(order, 'merchant'):
            merchant_user = order.merchant.user
        elif hasattr(order, 'trip'):
            merchant_user = order.trip.merchant.user
        else:
            merchant_user = None

        # Notify Customer
        Notification.objects.get_or_create(
            recipient=customer,
            notification_type='PAYMENT',
            title="Payment Confirmed",
            message=f"Payment for order {order_id} was successful!",
            data={"order_id": order_id, "status": "PAID"}
        )

        # Notify Merchant
        if merchant_user:
            Notification.objects.get_or_create(
                recipient=merchant_user,
                notification_type='PAYMENT',
                title="Order Paid",
                message=f"Order {order_id} has been paid via M-Pesa.",
                data={"order_id": order_id, "status": "PAID"}
            )


@receiver(post_save, sender=Notification)
def on_notification_created(sender, instance, created, **kwargs):
    print(f"[SIGNAL] on_notification_created fired! created={created}, notification={instance.id}, recipient={instance.recipient_id}")
    if created:
        try:
            # 1. Real-time WebSocket push
            push_websocket_live(instance.recipient_id, instance)
        except Exception as e:
            print(f"[SIGNAL] ERROR in push_websocket_live: {e}")
            import traceback
            traceback.print_exc()

        try:
            # 2. Async push notification (Firebase, etc.)
            deliver_push_notification_task.delay(str(instance.id))
            print(f"[SIGNAL] Celery task queued for notification {instance.id}")
        except Exception as e:
            print(f"[SIGNAL] ERROR queuing Celery task: {e}")
            import traceback
            traceback.print_exc()