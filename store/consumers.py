# store/consumers.py

import json
from decimal import Decimal
from channels.generic.websocket import AsyncJsonWebsocketConsumer
from django.contrib.auth.models import AnonymousUser
from channels.db import database_sync_to_async
from django.core.paginator import Paginator
from store.models import Notification
from store.serializers.notification import NotificationSerializer
from store.utils.notification_cache import (
    push_notification_to_cache,
    get_recent_notifications_from_cache,
    increment_unread_count,
    get_unread_count,
    set_unread_count,
)


def decimal_to_float(obj):
    """
    Recursively convert Decimal in dict/list to float for JSON serialization.
    """
    if isinstance(obj, list):
        return [decimal_to_float(i) for i in obj]
    elif isinstance(obj, dict):
        return {k: decimal_to_float(v) for k, v in obj.items()}
    elif isinstance(obj, Decimal):
        return float(obj)
    return obj


class OrderNotificationConsumer(AsyncJsonWebsocketConsumer):
    """
    WebSocket consumer for user-specific order notifications (Decimal-safe)
    """

    async def connect(self):
        user = self.scope.get("user")
        if not user or isinstance(user, AnonymousUser) or not user.is_authenticated:
            await self.accept()
            await self.send_json({"error": "User not authenticated"})
            return await self.close(code=4001)

        self.user = user
        self.group_name = f"user_{user.id}"
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

        unread_count = await database_sync_to_async(get_unread_count)(user.id)
        await self.send_json({
            "type": "connection.accepted",
            "message": "connected",
            "unread_count": unread_count
        })

    async def disconnect(self, close_code):
        if hasattr(self, "group_name"):
            await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def receive_json(self, content, **kwargs):
        action = content.get("action")
        try:
            if action == "fetch_recent":
                await self._handle_fetch_recent(content)
            elif action == "fetch_page":
                await self._handle_fetch_page(content)
            elif action == "mark_read":
                await self._handle_mark_read(content)
            else:
                await self.send_json({"type": "error", "message": "Unknown action"})
        except Exception as e:
            await self.send_json({"type": "error", "message": str(e)})

    # ------------------------------
    # Notification Handlers
    # ------------------------------

    async def _handle_fetch_recent(self, content):
        limit = int(content.get("limit", 20))
        recent = await database_sync_to_async(get_recent_notifications_from_cache)(self.user.id)
        if not recent:
            recent = await database_sync_to_async(
                lambda: list(Notification.objects.filter(user=self.user)
                             .order_by("-created_at")[:limit]
                             .values())
            )()

        # Ensure Decimal-safe meta
        recent = decimal_to_float(recent)
        await self.send_json({"type": "notifications.recent", "data": recent})

    async def _handle_fetch_page(self, content):
        page = int(content.get("page", 1))
        per_page = int(content.get("per_page", 20))
        qs = await database_sync_to_async(
            lambda: Notification.objects.filter(user=self.user).order_by("-created_at")
        )()

        paginator = Paginator(qs, per_page)
        page_obj = paginator.get_page(page)
        serialized = await database_sync_to_async(
            lambda: NotificationSerializer(page_obj.object_list, many=True).data
        )()

        # Ensure Decimal-safe meta
        serialized = decimal_to_float(serialized)

        await self.send_json({
            "type": "notifications.page",
            "page": page,
            "pages": paginator.num_pages,
            "data": serialized
        })

    async def _handle_mark_read(self, content):
        nid = content.get("notification_id")
        if not nid:
            await self.send_json({"type": "error", "message": "notification_id required"})
            return

        result = await database_sync_to_async(self._mark_read)(nid)
        await self.send_json({"type": "notifications.mark_read", "result": result})

        if result.get("success"):
            unread_count = await database_sync_to_async(get_unread_count)(self.user.id)
            await self.channel_layer.group_send(
                f"user_{self.user.id}",
                {"type": "update_unread_count", "unread_count": unread_count}
            )

    async def update_unread_count(self, event):
        await self.send_json({"type": "notifications.unread_count", "unread_count": event["unread_count"]})

    # ------------------------------
    # Order Update Event
    # ------------------------------

    async def order_update(self, event):
        # Ensure Decimal-safe payload & notification
        payload = decimal_to_float(event.get("payload", {}))
        notification = decimal_to_float(event.get("notification", {}))

        await self.send_json({
            "type": "order.update",
            "order_id": event["order_id"],
            "status": event["status"],
            "payload": payload,
            "notification": notification,
            "unread_count": event["unread_count"]
        })

    # ------------------------------
    # Helper Methods
    # ------------------------------

    def _mark_read(self, nid):
        try:
            notif = Notification.objects.get(id=nid, user=self.user)
            if not notif.is_read:
                notif.is_read = True
                notif.save(update_fields=["is_read", "updated_at"])
                cur_count = get_unread_count(self.user.id)
                set_unread_count(self.user.id, max(0, cur_count - 1))
            return {"success": True, "id": nid}
        except Notification.DoesNotExist:
            return {"success": False, "error": "Notification not found"}
