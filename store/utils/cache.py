from django.core.cache import cache
from django.conf import settings

# Default cache timeout (in seconds)
CACHE_TTL = getattr(settings, 'CACHE_TTL', 3600)
CACHE_KEY_REGISTRY = "cache_key_registry"


def get_cache_key(prefix, **kwargs):
    """
    Generate dynamic cache keys based on given parameters.
    Example:
        get_cache_key("category_list", page=2, query="electronics")
        => category_list:page=2:query=electronics
    """
    parts = [f"{key}={value}" for key, value in kwargs.items() if value]
    return f"{prefix}:" + ":".join(parts) if parts else prefix


def get_from_cache(key):
    """Retrieve cached data by key."""
    return cache.get(key)


def set_to_cache(key, data):
    """Set data in cache and register key."""
    cache.set(key, data, timeout=CACHE_TTL)
    register_cache_key(key)



def register_cache_key(key):
    """Keep a registry of all keys to enable pattern-based deletion."""
    keys = cache.get(CACHE_KEY_REGISTRY, set())
    if not isinstance(keys, set):
        keys = set()
    keys.add(key)
    cache.set(CACHE_KEY_REGISTRY, keys, timeout=None)


def delete_cache(prefix):
    """
    Delete all cached entries related to a prefix.
    Works even with dynamic keys (like category_list:page=1 etc).
    """
    keys = cache.get(CACHE_KEY_REGISTRY, set())
    if not isinstance(keys, set):
        keys = set()

    keys_to_delete = [k for k in keys if k.startswith(prefix)]
    if keys_to_delete:
        cache.delete_many(keys_to_delete)
        keys -= set(keys_to_delete)
        cache.set(CACHE_KEY_REGISTRY, keys, timeout=None)


def clear_all_cache():
    """(Optional) Utility to clear all application caches."""
    cache.clear()
    cache.delete(CACHE_KEY_REGISTRY)


def delete_cache_pattern(prefix):
    keys = cache.get(CACHE_KEY_REGISTRY, set())
    if not isinstance(keys, set):
        keys = set()
    keys_to_delete = [k for k in keys if k.startswith(prefix)]
    if keys_to_delete:
        cache.delete_many(keys_to_delete)
        keys -= set(keys_to_delete)
        cache.set(CACHE_KEY_REGISTRY, keys, timeout=None)
