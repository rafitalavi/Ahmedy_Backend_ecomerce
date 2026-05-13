# notifications/signals.py
import logging
from django.db.models.signals import post_save
from django.dispatch import receiver
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer

from orders.models import EcommerceOrder, MpesaPayment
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
                "title": notification.title,
                "message": notification.message,
                "type": notification.notification_type,
                "data": notification.data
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
def on_order_created(sender, instance, created, **kwargs):
    print(f"[SIGNAL] on_order_created fired! created={created}, order_id={instance.order_id}")
    if created:
        print(f"[SIGNAL] Creating customer notification for user {instance.customer.id}")
        # 1. Notify the CUSTOMER
        Notification.objects.create(
            recipient=instance.customer,
            notification_type='ORDER_UPDATE',
            title="Order Placed Successfully",
            message=f"Your order {instance.order_id} has been placed. Awaiting payment.",
            data={
                "order_id": instance.order_id,
                "role": "CUSTOMER",
                "total": str(instance.total_amount)
            }
        )
        print(f"[SIGNAL] Customer notification created")

        # 2. Notify the MERCHANT
        merchant_user = instance.merchant.user
        print(f"[SIGNAL] Creating merchant notification for user {merchant_user.id}")
        Notification.objects.create(
            recipient=merchant_user,
            notification_type='ORDER_UPDATE',
            title="New Order Received",
            message=f"You have a new order {instance.order_id} from {instance.customer.full_name or instance.customer.email}.",
            data={
                "order_id": instance.order_id,
                "role": "MERCHANT",
                "customer_name": instance.customer.full_name
            }
        )
        print(f"[SIGNAL] Merchant notification created")


@receiver(post_save, sender=MpesaPayment)
def notify_payment_success(sender, instance, **kwargs):
    print(f"[SIGNAL] notify_payment_success fired! is_successful={instance.is_successful}")
    if instance.is_successful:
        order = instance.order
        
        # Notify Customer
        Notification.objects.create(
            recipient=order.customer,
            notification_type='PAYMENT',
            title="Payment Confirmed",
            message=f"Payment for order {order.order_id} was successful!",
            data={"order_id": order.order_id, "status": "PAID"}
        )

        # Notify Merchant
        Notification.objects.create(
            recipient=order.merchant.user,
            notification_type='PAYMENT',
            title="Order Paid",
            message=f"Order {order.order_id} has been paid via M-Pesa.",
            data={"order_id": order.order_id, "status": "PAID"}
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