import os
from celery import Celery

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'core.settings')

# This "app" variable is what Celery is looking for
app = Celery('core') 

app.config_from_object('django.conf:settings', namespace='CELERY')
app.autodiscover_tasks()