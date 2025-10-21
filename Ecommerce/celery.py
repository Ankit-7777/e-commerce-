import os
import multiprocessing
from celery import Celery
from celery.schedules import crontab

# Fix for Windows multiprocessing
if os.name == "nt":
    multiprocessing.set_start_method("spawn", force=True)

# Set default Django settings module
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "Ecommerce.settings")

# Create Celery app
app = Celery("Ecommerce")

# Load configuration from Django settings using CELERY_ namespace
app.config_from_object("django.conf:settings", namespace="CELERY")

# Auto-discover tasks from all installed apps
app.autodiscover_tasks()


@app.task(bind=True)
def debug_task(self):
    """A simple debug task for testing Celery setup"""
    print(f"Request: {self.request!r}")
