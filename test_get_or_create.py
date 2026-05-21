import os
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "core.settings")
import django
django.setup()
from notifications_app.models import Notification
from accounts.models import User

user = User.objects.first()
try:
    notif, created = Notification.objects.get_or_create(
        recipient=user,
        notification_type='ORDER_UPDATE',
        title="Test Title",
        message="Test Message",
        data={"order_id": "TEST-123", "status": "TEST"}
    )
    print("SUCCESS!", notif.id, "created:", created)
except Exception as e:
    import traceback
    traceback.print_exc()
