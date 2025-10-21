from django.db import models
from django.core.validators import RegexValidator
from django.core.exceptions import ValidationError
from store.models.base import BaseModel
from store.models.user import User


class Address(BaseModel):
    ADDRESS_TYPE_CHOICES = [
        ("home", "Home"),
        ("office", "Office"),
        ("other", "Other"),
    ]

    user = models.ForeignKey(User, related_name="addresses", on_delete=models.CASCADE)
    address_type = models.CharField(max_length=20, choices=ADDRESS_TYPE_CHOICES, default="home")
    address_line = models.CharField(max_length=255)
    city = models.CharField(max_length=100)
    state = models.CharField(max_length=100)
    country = models.CharField(max_length=100, default="India")
    pincode = models.CharField(
        max_length=10,
        validators=[
            RegexValidator(r"^\d{6}$", "Pincode must be a valid 6-digit number."),
        ],
    )
    is_default = models.BooleanField(default=False)

    class Meta:
        verbose_name_plural = "Addresses"
        ordering = ["-is_default", "-created_at"]
        unique_together = ("user", "address_line", "pincode")

    def __str__(self):
        return f"{self.user.first_name or self.user.email} - {self.address_type} ({self.city})"

    def clean(self):
        if self.user.addresses.exclude(pk=self.pk).count() >= 10:
            raise ValidationError("You can only add up to 10 addresses per user.")
        if self.is_default:
            self.user.addresses.exclude(pk=self.pk).update(is_default=False)

    def save(self, *args, **kwargs):
        self.full_clean()
        if not self.user.addresses.exists():
            self.is_default = True

        super().save(*args, **kwargs)
