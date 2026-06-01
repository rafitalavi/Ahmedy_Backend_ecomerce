# core/firebase_init.py
"""
Singleton Firebase Admin SDK initializer.
Imported once at Django startup via core/__init__.py.
"""
import logging
import firebase_admin
from firebase_admin import credentials
from django.conf import settings

logger = logging.getLogger(__name__)

_firebase_app = None


def get_firebase_app():
    """Return the default Firebase app, initializing it on first call."""
    global _firebase_app
    if _firebase_app is not None:
        return _firebase_app

    cred_path = getattr(settings, 'FIREBASE_CREDENTIALS_PATH', None)
    if not cred_path:
        logger.warning(
            "FIREBASE_CREDENTIALS_PATH is not set in settings. "
            "Push notifications will NOT work."
        )
        return None

    try:
        cred = credentials.Certificate(cred_path)
        _firebase_app = firebase_admin.initialize_app(cred)
        logger.info("Firebase Admin SDK initialized successfully.")
    except Exception as e:
        logger.error(f"Failed to initialize Firebase Admin SDK: {e}")
        _firebase_app = None

    return _firebase_app


# Initialize on module import (i.e. at Django startup)
get_firebase_app()
