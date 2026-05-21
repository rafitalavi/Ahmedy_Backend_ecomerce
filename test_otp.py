import os
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "core.settings")
import django
django.setup()
from delivery_app.models import DeliveryTask
from delivery_app.serializers import DeliveryVerifySerializer
task = DeliveryTask.objects.get(task_id='TSK-20260514-4A0139')
order = task.order
print("Task Status:", task.status)
print("Merchant OTP:", order.merchant_otp)
print("Receiver OTP:", order.receiver_otp)
# Simulate verify
serializer = DeliveryVerifySerializer(data={"otp": order.merchant_otp}, context={"task": task})
if serializer.is_valid():
    print("VALID!")
    serializer.save()
    print("New Task Status:", task.status)
else:
    print("ERRORS:", serializer.errors)
