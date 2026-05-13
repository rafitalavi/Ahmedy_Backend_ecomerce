# notifications/tasks.py
from celery import shared_task
from .utils import send_push_notification
from .models import Notification, UserNotificationSettings

@shared_task(
    bind=True, 
    autoretry_for=(Exception,), 
    retry_backoff=True, 
    max_retries=5
)
def deliver_push_notification_task(self, notification_id):
    try:
        notification = Notification.objects.get(id=notification_id)
        user = notification.recipient
        
        # Double check preference inside the task
        settings, _ = UserNotificationSettings.objects.get_or_create(user=user)
        
        if settings.is_notify_me:
            # Helper that calls Firebase Admin SDK
            send_push_notification(
                user=user,
                title=notification.title,
                message=notification.message,
                data_payload=notification.data,
                notification_type=notification.notification_type
            )
    except Notification.DoesNotExist:
        pass