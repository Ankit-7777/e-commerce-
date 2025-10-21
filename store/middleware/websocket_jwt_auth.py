import jwt
import logging
from django.conf import settings
from urllib.parse import parse_qs
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from channels.db import database_sync_to_async
from channels.middleware import BaseMiddleware
from rest_framework_simplejwt.settings import api_settings

logger = logging.getLogger("django")
User = get_user_model()


class JWTAuthMiddleware(BaseMiddleware):
    """Authenticate WebSocket connections via JWT token in query params."""

    async def __call__(self, scope, receive, send):
        query_string = parse_qs(scope.get("query_string", b"").decode())
        token = query_string.get("token", [None])[0]

        if not token:
            logger.warning("[WebSocket] Missing JWT token in connection request.")
            scope["user"] = AnonymousUser()
        else:
            try:
                # Decode JWT using SIMPLE_JWT settings
                signing_key = getattr(settings, "SIMPLE_JWT", {}).get(
                    "SIGNING_KEY", settings.SECRET_KEY
                )
                algorithm = getattr(settings, "SIMPLE_JWT", {}).get("ALGORITHM", "HS256")
                decoded = jwt.decode(token, signing_key, algorithms=[algorithm])

                user_id = decoded.get("user_id") or decoded.get("id") or decoded.get("sub")
                if not user_id:
                    raise jwt.InvalidTokenError("Missing user_id claim")

                user = await database_sync_to_async(User.objects.get)(id=user_id)
                scope["user"] = user
                logger.info(f"[WebSocket Auth] Authenticated user {user.email}")

            except jwt.ExpiredSignatureError:
                logger.warning("[WebSocket Auth] Token expired.")
                scope["user"] = AnonymousUser()
            except (jwt.DecodeError, jwt.InvalidTokenError) as e:
                logger.warning(f"[WebSocket Auth] Invalid token: {e}")
                scope["user"] = AnonymousUser()
            except User.DoesNotExist:
                logger.warning("[WebSocket Auth] User not found for given token.")
                scope["user"] = AnonymousUser()

        return await super().__call__(scope, receive, send)
