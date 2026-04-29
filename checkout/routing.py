# orders/routing.py
from django.urls import re_path
from . import consumers

websocket_urlpatterns = [
    # Matches the user_cart_{id} logic in our broadcast
    re_path(r'ws/cart/$', consumers.CartConsumer.as_asgi()),
]