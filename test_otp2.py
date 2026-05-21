import os
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "core.settings")
import django
django.setup()
from delivery_app.models import DeliveryTask
from delivery_app.serializers import DeliveryVerifySerializer
task = DeliveryTask.objects.get(task_id='TSK-20260514-4A0139')
order = task.order
serializer = DeliveryVerifySerializer(data={"otp": order.receiver_otp}, context={"task": task})
if serializer.is_valid():
    print("VALID DELIVERY!")
    serializer.save()
    print("New Task Status:", task.status)
else:
    print("ERRORS:", serializer.errors)
