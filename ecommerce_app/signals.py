from django.db.models.signals import post_save
from django.dispatch import receiver
from django.contrib.contenttypes.models import ContentType
from orders.models import EcommerceOrder
from delivery_app.models import DeliveryTask

@receiver(post_save, sender=EcommerceOrder)
def sync_ecommerce_delivery_task(sender, instance, **kwargs):
    """
    This signal listens to order.save() from your View 
    and manages the DeliveryTask lifecycle.
    """
    order_type = ContentType.objects.get_for_model(instance)

    # 1. CREATE TASK when merchant hits READY
    if instance.status == EcommerceOrder.OrderStatus.READY:
        # get_or_create prevents duplicate tasks if save() is called twice
        DeliveryTask.objects.get_or_create(
            content_type=order_type,
            object_id=instance.id,
            defaults={
                'status': DeliveryTask.TaskStatus.AVAILABLE,
                'delivery_boy_fee': instance.delivery_fee
            }
        )

    # 2. UPDATE TASK to 'On the Way' when courier hits SHIPPED
    elif instance.status == EcommerceOrder.OrderStatus.SHIPPED:
        DeliveryTask.objects.filter(
            content_type=order_type,
            object_id=instance.id
        ).update(status=DeliveryTask.TaskStatus.PICKED_UP)