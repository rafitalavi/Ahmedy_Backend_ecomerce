# core/__init__.py
# This will make sure the Celery app is always imported when
# Django starts so that shared_task will use this app.
from .celery import app as celery_app

# Initialize Firebase Admin SDK at startup so push notifications work.
import core.firebase_init  # noqa: F401

__all__ = ('celery_app',)
