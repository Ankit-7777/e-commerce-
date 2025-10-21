from django.apps import AppConfig


class StoreConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'store'

    def ready(self):
        # Import inside ready() so it's executed after apps are loaded
        from auditlog.registry import auditlog
        from .models.user import User
        from . import signals 

        auditlog.register(User)
