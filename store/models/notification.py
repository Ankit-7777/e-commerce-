from django.db import models
from django.utils import timezone
from store.models.base import BaseModel
from store.models.user import User

class Notification(BaseModel):
    """
    Stores notifications for users (persisted).
    Use 'is_read' to track unread count.
    """
    user = models.ForeignKey(User, related_name="notifications", on_delete=models.CASCADE)
    title = models.CharField(max_length=255)
    message = models.TextField()
    type = models.CharField(max_length=50, default="order.update")  # e.g., order.update, order.created
    target_object = models.CharField(max_length=100, null=True, blank=True)  # e.g., "order:123"
    is_read = models.BooleanField(default=False)
    meta = models.JSONField(default=dict, blank=True)  # optional payload details

    class Meta:
        ordering = ["-created_at"]

    def mark_read(self):
        if not self.is_read:
            self.is_read = True
            self.save(update_fields=["is_read", "updated_at"])
            return True
        return False

    def as_dict(self):
        return {
            "id": self.id,
            "title": self.title,
            "message": self.message,
            "type": self.type,
            "target_object": self.target_object,
            "is_read": self.is_read,
            "meta": self.meta,
            "created_at": self.created_at.isoformat(),
        }
