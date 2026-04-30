"""
ASGI config for core project.

It exposes the ASGI callable as a module-level variable named ``application``.

For more information on this file, see
https://docs.djangoproject.com/en/6.0/howto/deployment/asgi/
"""

# import os

# from django.core.asgi import get_asgi_application

# os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'core.settings')

# application = get_asgi_application()


# your_project_name/asgi.py
# checkout/middleware.py
import os
import django
from django.conf import settings
from django.core.asgi import get_asgi_application
from django.contrib.staticfiles.handlers import ASGIStaticFilesHandler

# 1. Set the settings module first
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'core.settings')

# 2. Initialize Django (This loads the apps and settings)
django.setup()

# 3. Import everything else AFTER django.setup()
from channels.routing import ProtocolTypeRouter, URLRouter
from checkout.middleware import JWTAuthMiddleware 
import checkout.routing

http_application = get_asgi_application()

if settings.DEBUG:
    http_application = ASGIStaticFilesHandler(http_application)

application = ProtocolTypeRouter({
    "http": http_application,
    "websocket": JWTAuthMiddleware(
        URLRouter(
            checkout.routing.websocket_urlpatterns
        )
    ),
})