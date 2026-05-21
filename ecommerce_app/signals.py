from django.db.models.signals import post_save
from django.dispatch import receiver
from django.contrib.contenttypes.models import ContentType
from orders.models import EcommerceOrder
from delivery_app.models import DeliveryTask

# @receiver(post_save, sender=EcommerceOrder)
# def sync_ecommerce_delivery_task(sender, instance, **kwargs):
#     """
#     This signal listens to order.save() from your View 
#     and manages the DeliveryTask lifecycle.
#     """
#     order_type = ContentType.objects.get_for_model(instance)

#     # 1. CREATE TASK when merchant hits READY
#     if instance.status == EcommerceOrder.OrderStatus.READY:
#         # get_or_create prevents duplicate tasks if save() is called twice
#         DeliveryTask.objects.get_or_create(
#             content_type=order_type,
#             object_id=instance.id,
#             defaults={
#                 'status': DeliveryTask.TaskStatus.AVAILABLE,
#                 'delivery_boy_fee': instance.delivery_fee
#             }
#         )

#     # 2. UPDATE TASK to 'On the Way' when courier hits SHIPPED
#     elif instance.status == EcommerceOrder.OrderStatus.SHIPPED:
#         DeliveryTask.objects.filter(
#             content_type=order_type,
#             object_id=instance.id
#         ).update(status=DeliveryTask.TaskStatus.PICKED_UP)

from django.db.models.signals import post_save
from django.dispatch import receiver

from notifications_app.models import Notification
from .utils import calculate_distance # Import the haversine function

@receiver(post_save, sender=EcommerceOrder)
def manage_ecommerce_notifications_and_tasks(sender, instance, created, **kwargs):
    order_type = ContentType.objects.get_for_model(instance)
    
    # --- 1. NOTIFY CUSTOMER ON PROCESSING ---
    if instance.status == EcommerceOrder.OrderStatus.PROCESSING:
        Notification.objects.get_or_create(
            recipient=instance.customer,
            notification_type='ORDER_UPDATE',
            title="Order Processing",
            message=f"The merchant is now preparing your order {instance.order_id}.",
            data={"order_id": instance.order_id, "status": "PROCESSING"}
        )

    # --- 2. NOTIFY CUSTOMER & FIND COURIERS ON READY ---
    elif instance.status == EcommerceOrder.OrderStatus.READY:
        # Notify Customer
        Notification.objects.get_or_create(
            recipient=instance.customer,
            notification_type='ORDER_UPDATE',
            title="Order Ready",
            message=f"Your order {instance.order_id} is ready for delivery!",
            data={"order_id": instance.order_id, "status": "READY"}
        )

        # Handle Delivery Task Creation
        task, task_created = DeliveryTask.objects.get_or_create(
            content_type=order_type,
            object_id=instance.id,
            defaults={
                'status': DeliveryTask.TaskStatus.AVAILABLE,
                'delivery_boy_fee': instance.delivery_fee
            }
        )

        if task_created:
            # Find and Notify Couriers within 5km
            merchant_lat = instance.merchant.latitude
            merchant_lon = instance.merchant.longitude
            
            from user_locations.models import DeliveryLiveLocation
            
            # Get couriers with live locations
            active_locations = DeliveryLiveLocation.objects.select_related('delivery_boy__user').all()
            
            for loc in active_locations:
                courier_user = loc.delivery_boy.user
                
                # Check if courier is available (not currently on an ACCEPTED or PICKED_UP task)
                is_busy = DeliveryTask.objects.filter(
                    courier=courier_user, 
                    status__in=[DeliveryTask.TaskStatus.ACCEPTED, DeliveryTask.TaskStatus.PICKED_UP]
                ).exists()

                if not is_busy:
                    dist = calculate_distance(
                        float(merchant_lat), float(merchant_lon), 
                        float(loc.latitude), float(loc.longitude)
                    )
                    
                    if dist <= 5.0:  # 5km radius
                        Notification.objects.create(
                            recipient=courier_user,
                            notification_type='DELIVERY_TASK',
                            title="New Delivery Task Available",
                            message=f"Pickup available at {instance.merchant.business_name} ({round(dist, 1)}km away).",
                            data={
                                "task_id": str(task.id),
                                "order_id": instance.order_id,
                                "distance": dist
                            }
                        )

    # --- 3. UPDATE TASK ON SHIPPED ---
    elif instance.status == EcommerceOrder.OrderStatus.SHIPPED:
        DeliveryTask.objects.filter(
            content_type=order_type,
            object_id=instance.id
        ).update(status=DeliveryTask.TaskStatus.PICKED_UP)