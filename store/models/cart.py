from django.db import models
from store.models.base import BaseModel
from store.models.user import User
from store.models.product import Product
from django.core.exceptions import ValidationError

class Cart(BaseModel):
    user = models.OneToOneField(User, related_name='cart', on_delete=models.CASCADE)

    def __str__(self):
        return f"Cart({self.user.email})"

    def get_total_value(self):
        return sum(item.get_total_price() for item in self.items.filter(is_deleted=False))


class CartItem(BaseModel):
    cart = models.ForeignKey(Cart, related_name='items', on_delete=models.CASCADE)
    product = models.ForeignKey(Product, related_name='cart_items', on_delete=models.PROTECT)
    quantity = models.PositiveIntegerField(default=1)

    class Meta:
        unique_together = ('cart', 'product')
        indexes = [
            models.Index(fields=['cart', 'product']),
        ]

    def __str__(self):
        return f"{self.product.name} x {self.quantity}"

    def clean(self):
        if self.quantity < 1:
            raise ValidationError("Quantity must be at least 1")
        if self.quantity > self.product.stock:
            raise ValidationError(f"Only {self.product.stock} units of {self.product.name} available")

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    def get_total_price(self):
        return self.product.price * self.quantity
