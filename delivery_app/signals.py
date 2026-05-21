from django.db.models.signals import post_save
from django.dispatch import receiver
from .models import DeliveryTask
from notifications_app.models import Notification

@receiver(post_save, sender=DeliveryTask)
def on_delivery_task_updated(sender, instance, created, **kwargs):
    """
    Handles notifications for the Courier lifecycle: 
    Accepted -> Picked Up -> Delivered
    """
    # Use content_type to find the original order (Ecommerce or Restaurant)
    order = instance.order
    if not order:
        return

    # 1. TASK ACCEPTED (Notify Customer and Merchant)
    if instance.status == DeliveryTask.TaskStatus.ACCEPTED:
        # Notify Customer
        Notification.objects.get_or_create(
            recipient=order.customer,
            notification_type='ORDER_UPDATE',
            title="Courier Assigned",
            message=f"Courier {instance.courier.full_name} has accepted your order and is heading to the store.",
            data={"order_id": order.order_id, "courier_name": instance.courier.full_name, "status": "ACCEPTED"}
        )
        # Notify Merchant
        Notification.objects.get_or_create(
            recipient=order.merchant.user,
            notification_type='ORDER_UPDATE',
            title="Courier Found",
            message=f"Courier {instance.courier.full_name} is coming to pick up order {order.order_id}.",
            data={"order_id": order.order_id, "status": "COURIER_ACCEPTED"}
        )

    # 2. TASK PICKED UP (Notify Customer)
    elif instance.status == DeliveryTask.TaskStatus.PICKED_UP:
        Notification.objects.get_or_create(
            recipient=order.customer,
            notification_type='ORDER_UPDATE',
            title="Order En Route",
            message=f"Your order {order.order_id} has been picked up and is on the way!",
            data={"order_id": order.order_id, "status": "SHIPPED"}
        )

    # 3. TASK DELIVERED (Notify Customer and Merchant)
    elif instance.status == DeliveryTask.TaskStatus.DELIVERED:
        # Notify Customer
        Notification.objects.get_or_create(
            recipient=order.customer,
            notification_type='ORDER_UPDATE',
            title="Order Delivered",
            message=f"Enjoy your meal/purchase! Order {order.order_id} has been delivered.",
            data={"order_id": order.order_id, "status": "COMPLETED"}
        )
        # Notify Merchant (Success confirmation)
        Notification.objects.get_or_create(
            recipient=order.merchant.user,
            notification_type='ORDER_UPDATE',
            title="Delivery Completed",
            message=f"Order {order.order_id} was successfully delivered by {instance.courier.full_name}.",
            data={"order_id": order.order_id, "status": "DELIVERED"}
        )