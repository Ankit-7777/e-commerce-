from django.core.cache import cache
from django.conf import settings
import json

CACHE_TTL = getattr(settings, "CACHE_TTL", 3600)

def _notifications_cache_key(user_id):
    return f"notifications:user:{user_id}:recent"

def _unread_count_cache_key(user_id):
    return f"notifications:user:{user_id}:unread_count"

def push_notification_to_cache(user_id, notif_dict, max_items=50):
    key = _notifications_cache_key(user_id)
    data = cache.get(key)
    if data:
        try:
            arr = json.loads(data)
        except Exception:
            arr = []
    else:
        arr = []
    arr.insert(0, notif_dict)
    arr = arr[:max_items]
    cache.set(key, json.dumps(arr), timeout=CACHE_TTL)

def get_recent_notifications_from_cache(user_id):
    key = _notifications_cache_key(user_id)
    data = cache.get(key)
    if not data:
        return []
    try:
        return json.loads(data)
    except Exception:
        return []

def increment_unread_count(user_id, delta=1):
    key = _unread_count_cache_key(user_id)
    count = cache.get(key)
    try:
        count = int(count) if count is not None else 0
    except Exception:
        count = 0
    count += delta
    cache.set(key, count, timeout=CACHE_TTL)
    return count

def get_unread_count(user_id):
    key = _unread_count_cache_key(user_id)
    count = cache.get(key)
    try:
        return int(count) if count is not None else 0
    except Exception:
        return 0

def set_unread_count(user_id, value):
    key = _unread_count_cache_key(user_id)
    cache.set(key, int(value), timeout=CACHE_TTL)
