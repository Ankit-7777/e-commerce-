from django.core.management.base import BaseCommand
from store.utils.redis_monitor import monitor_redis_caches

class Command(BaseCommand):
    help = "Monitor Redis cache TTLs and refresh keys if near expiry."

    def handle(self, *args, **options):
        monitor_redis_caches()
        self.stdout.write(self.style.SUCCESS("Redis cache monitor executed successfully."))
