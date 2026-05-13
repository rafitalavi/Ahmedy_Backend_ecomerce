"""
Quick test: create a Notification and see if the signal fires.
Run with: python manage.py shell < test_notification.py
"""
import django
import os
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'core.settings')
django.setup()

from notifications_app.models import Notification
from django.contrib.auth import get_user_model

User = get_user_model()

# Get the first user to test with
user = User.objects.first()
if user:
    print(f"\n{'='*60}")
    print(f"TEST: Creating notification for user: {user.email} (id={user.id})")
    print(f"{'='*60}\n")
    
    n = Notification.objects.create(
        recipient=user,
        notification_type='SYSTEM',
        title="Test Notification",
        message="This is a test notification to verify signals work.",
        data={"test": True}
    )
    print(f"\n{'='*60}")
    print(f"TEST COMPLETE: Notification {n.id} created.")
    print(f"If you see [SIGNAL] and [WS-PUSH] lines above, signals ARE working.")
    print(f"{'='*60}\n")
else:
    print("ERROR: No users found in the database!")
