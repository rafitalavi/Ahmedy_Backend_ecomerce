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
from django.core.asgi import get_asgi_application

# 1. Set the settings module first
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'core.settings')

# 2. Initialize Django (This loads the apps and settings)
django.setup()

# 3. Import everything else AFTER django.setup()
from channels.routing import ProtocolTypeRouter, URLRouter
from checkout.middleware import JWTAuthMiddleware 
import checkout.routing

application = ProtocolTypeRouter({
    "http": get_asgi_application(),
    "websocket": JWTAuthMiddleware(
        URLRouter(
            checkout.routing.websocket_urlpatterns
        )
    ),
})