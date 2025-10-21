# Ecommerce/asgi.py

import os
import django
from channels.routing import ProtocolTypeRouter, URLRouter
from django.core.asgi import get_asgi_application
from django.urls import re_path
from store.middleware.websocket_jwt_auth import JWTAuthMiddleware
from store.routing import websocket_urlpatterns

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "Ecommerce.settings")
django.setup()

application = ProtocolTypeRouter({
    # Handles traditional HTTP requests
    "http": get_asgi_application(),
    # Handles WebSocket connections
    "websocket": JWTAuthMiddleware(
        URLRouter(websocket_urlpatterns)
    ),
})
