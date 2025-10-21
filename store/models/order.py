import logging
from decimal import Decimal
from django.db import models, transaction
from django.core.exceptions import ValidationError
from store.models.base import BaseModel
from store.models.user import User
from store.models.product import Product
from store.models.address import Address

logger = logging.getLogger(__name__)


class Order(BaseModel):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('confirmed', 'Confirmed'),
        ('shipped', 'Shipped'),
        ('delivered', 'Delivered'),
        ('cancelled', 'Cancelled'),
    ]

    PAYMENT_STATUS_CHOICES = [
        ('unpaid', 'Unpaid'),
        ('paid', 'Paid'),
        ('refunded', 'Refunded'),
        ('failed', 'Failed'),
    ]

    user = models.ForeignKey(User, related_name='orders', on_delete=models.CASCADE)
    address = models.ForeignKey(Address, related_name='orders', on_delete=models.PROTECT)
    total_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0.0)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    payment_status = models.CharField(max_length=20, choices=PAYMENT_STATUS_CHOICES, default='unpaid')

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Order #{self.id} - {self.user.email} ({self.status})"

    def clean(self):
        """Ensure the order’s address belongs to the same user."""
        if self.address.user != self.user:
            raise ValidationError("Selected address does not belong to this user.")

    @transaction.atomic
    def update_total(self):
        """Recalculate total price from order items."""
        total = sum(item.get_total_price() for item in self.items.all())
        self.total_amount = round(Decimal(total), 2)
        self.save(update_fields=['total_amount'])
        logger.info(f"Order #{self.id} total updated: ₹{self.total_amount}")
        return self.total_amount

    @transaction.atomic
    def confirm_order(self):
        """Confirm order and deduct stock from each product."""
        try:
            for item in self.items.select_related('product'):
                product = item.product
                if product.stock < item.quantity:
                    logger.warning(f"Insufficient stock for {product.name}")
                    raise ValidationError(f"Insufficient stock for {product.name}")
                product.stock -= item.quantity
                product.save(update_fields=['stock'])
            self.status = 'confirmed'
            self.save(update_fields=['status'])
            logger.info(f"Order #{self.id} confirmed and stock updated.")
        except Exception as e:
            logger.error(f"Failed to confirm order #{self.id}: {str(e)}")
            raise

    @transaction.atomic
    def cancel_order(self):
        """Cancel order and restore stock for each product."""
        if self.status not in ['pending', 'confirmed']:
            raise ValidationError("Order cannot be cancelled in its current state.")
        try:
            for item in self.items.select_related('product'):
                product = item.product
                product.stock += item.quantity
                product.save(update_fields=['stock'])
            self.status = 'cancelled'
            self.save(update_fields=['status'])
            logger.info(f"Order #{self.id} cancelled and stock restored.")
        except Exception as e:
            logger.error(f"Failed to cancel order #{self.id}: {str(e)}")
            raise


class OrderItem(BaseModel):
    order = models.ForeignKey(Order, related_name='items', on_delete=models.CASCADE)
    product = models.ForeignKey(Product, related_name='order_items', on_delete=models.PROTECT)
    quantity = models.PositiveIntegerField(default=1)
    price = models.DecimalField(max_digits=10, decimal_places=2)

    def __str__(self):
        return f"{self.product.name} x {self.quantity}"

    def get_total_price(self):
        return round(self.price * self.quantity, 2)

    def clean(self):
        if self.quantity <= 0:
            raise ValidationError("Quantity must be greater than zero.")
        if self.price <= 0:
            raise ValidationError("Price must be greater than zero.")

    def save(self, *args, **kwargs):
        self.clean()
        super().save(*args, **kwargs)
