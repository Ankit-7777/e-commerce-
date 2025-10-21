import json
import logging
from django.conf import settings
from django.core.cache import cache
from django.utils import timezone
from datetime import timedelta
from store.models import Product, Category
from store.serializers import ProductSerializer, CategorySerializer

logger = logging.getLogger(__name__)


DEFAULT_CACHE_TTL = getattr(settings, "CACHE_TTL", 600)
TTL_REFRESH_THRESHOLD = 120  # seconds


def get_cache_backend():
    """Return raw Redis client if django-redis is used."""
    try:
        return cache.client.get_client()
    except Exception:
        return None


def get_all_cache_keys(pattern="*"):
    """Fetch all Redis keys (for monitoring/debugging)."""
    client = get_cache_backend()
    if not client:
        return []
    try:
        return [key.decode("utf-8") for key in client.scan_iter(match=pattern)]
    except Exception as e:
        logger.error("Failed to fetch Redis keys: %s", e)
        return []


def check_key_ttl(key):
    """Return TTL for a specific Redis key."""
    client = get_cache_backend()
    if not client:
        return None
    try:
        ttl = client.ttl(key)
        return ttl if ttl != -2 else None  # -2 means key does not exist
    except Exception as e:
        logger.error("Failed to get TTL for key %s: %s", key, e)
        return None


def refresh_key_if_needed(key, refresh_callback):
    """Auto-refresh a key if it's close to expiry."""
    ttl = check_key_ttl(key)
    if ttl is not None and ttl < TTL_REFRESH_THRESHOLD:
        logger.info("Refreshing Redis key nearing expiry: %s", key)
        refresh_callback()
        cache.touch(key, DEFAULT_CACHE_TTL)  # extend TTL
        logger.info("TTL refreshed for %s", key)


def refresh_product_cache():
    """Rebuild product cache."""
    from store.utils.cache import get_cache_key, set_to_cache
    queryset = Product.objects.filter(is_active=True).select_related("category")
    serializer = ProductSerializer(queryset, many=True)
    cache_key = get_cache_key("product_list", "")
    set_to_cache(cache_key, serializer.data)
    logger.info("Product cache refreshed at %s", timezone.now())


def refresh_category_cache():
    """Rebuild category cache."""
    from store.utils.cache import set_to_cache
    queryset = Category.objects.all()
    serializer = CategorySerializer(queryset, many=True)
    cache_key = "category_list"
    set_to_cache(cache_key, serializer.data)
    logger.info("Category cache refreshed at %s", timezone.now())


def monitor_redis_caches():
    """
    Scan important cache keys, check TTLs, and refresh if needed.
    You can call this manually (via management command) or via cron.
    """
    monitored_keys = {
        "product_list": refresh_product_cache,
        "category_list": refresh_category_cache,
    }

    for key_prefix, refresh_func in monitored_keys.items():
        keys = [k for k in get_all_cache_keys(f"{key_prefix}:*") if "deleted" not in k]
        for key in keys:
            refresh_key_if_needed(key, refresh_func)
