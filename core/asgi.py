# core/asgi.py

import os
import django
from django.conf import settings
from django.core.asgi import get_asgi_application
from django.contrib.staticfiles.handlers import ASGIStaticFilesHandler

# 1. Set the settings module first
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'core.settings')

# 2. Initialize Django
django.setup()

# 3. Import everything else AFTER django.setup()
from channels.routing import ProtocolTypeRouter, URLRouter
from checkout.middleware import JWTAuthMiddleware 
import checkout.routing
import notifications_app.routing  # <--- ADD THIS IMPORT HERE

http_application = get_asgi_application()

if settings.DEBUG:
    http_application = ASGIStaticFilesHandler(http_application)

application = ProtocolTypeRouter({
    "http": http_application,
    "websocket": JWTAuthMiddleware(
        URLRouter(
            # Combine the routing lists using the imported modules
            checkout.routing.websocket_urlpatterns +
            notifications_app.routing.websocket_urlpatterns
        )
    ),
})