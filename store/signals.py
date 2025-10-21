# store/signals.py
from django.db.models.signals import post_save
from django.dispatch import receiver
from store.models.order import Order
from store.models.notification import Notification
from store.utils.notification_cache import push_notification_to_cache, increment_unread_count
from store.utils.notification_cache import get_unread_count
from decimal import Decimal

def decimal_to_float(obj):
    if isinstance(obj, list):
        return [decimal_to_float(i) for i in obj]
    elif isinstance(obj, dict):
        return {k: decimal_to_float(v) for k, v in obj.items()}
    elif isinstance(obj, Decimal):
        return float(obj)
    return obj

@receiver(post_save, sender=Order)
def order_post_save(sender, instance: Order, created, **kwargs):
    """
    Create a notification whenever an order is created or updated.
    """
    user_id = instance.user.id
    payload = {
        "id": instance.id,
        "status": instance.status,
        "payment_status": instance.payment_status,
        "total_amount": float(instance.total_amount),  # decimal-safe
        "items": [
            {
                "id": item.id,
                "product": item.product.name,
                "quantity": item.quantity,
                "price": float(item.price),  # decimal-safe
                "total": float(item.get_total_price()),  # decimal-safe
            }
            for item in instance.items.all()
        ]
    }

    notification = Notification.objects.create(
        user_id=user_id,
        title=f"Order #{instance.id} {'created' if created else 'updated'}",
        message=f"Order #{instance.id} status: {instance.status}",
        type="order.update",
        target_object=f"order:{instance.id}",
        meta=payload,
    )

    # push to cache & increment unread count
    payload_safe = decimal_to_float(payload)
    push_notification_to_cache(user_id, notification.as_dict())
    increment_unread_count(user_id)
