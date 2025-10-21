from django.db import models
from django.utils.timezone import now
from simple_history.models import HistoricalRecords
from auditlog.models import AuditlogHistoryField

class BaseModel(models.Model):
    created_at = models.DateTimeField(default=now)
    updated_at = models.DateTimeField(auto_now=True)
    is_active = models.BooleanField(default=True)
    is_deleted = models.BooleanField(default=False)
    
    history = HistoricalRecords(inherit=True)
    audit_history = AuditlogHistoryField()

    class Meta:
        abstract = True
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["created_at"]),
            models.Index(fields=["updated_at"]),
        ]

    def save(self, *args, **kwargs):
        if not self.created_at:
            self.created_at = now()
        self.updated_at = now()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.__class__.__name__} (ID: {self.id}) - Created at: {self.created_at}, Updated at: {self.updated_at}, Deleted: {self.is_deleted}"

    def delete(self, *args, **kwargs):
        self.is_deleted = True
        self.save(update_fields=["is_deleted"])
        return self.is_deleted

    def hard_delete(self, *args, **kwargs):
        super().delete(*args, **kwargs)
        return True

    def restore(self, *args, **kwargs):
        self.is_deleted = False
        self.save(update_fields=["is_deleted"])
        return not self.is_deleted
