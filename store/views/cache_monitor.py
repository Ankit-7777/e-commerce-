from rest_framework.views import APIView
from rest_framework.permissions import IsAdminUser
from rest_framework.response import Response
from store.utils.redis_monitor import get_all_cache_keys, check_key_ttl

class RedisMonitorView(APIView):
    permission_classes = [IsAdminUser]

    def get(self, request):
        keys = get_all_cache_keys("product_list*") + get_all_cache_keys("category_list*")
        data = []
        for key in keys:
            ttl = check_key_ttl(key)
            data.append({
                "key": key,
                "ttl_seconds": ttl,
                "expires_in": f"{ttl//60} min {ttl%60} sec" if ttl else "∞"
            })
        return Response({"message": "Redis Cache TTLs", "data": data})
