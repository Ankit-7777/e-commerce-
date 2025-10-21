from django.db import models
from store.models.base import BaseModel
from store.models.user import User
from store.models.product import Product

class Review(BaseModel):
    user = models.ForeignKey(User, related_name='reviews', on_delete=models.CASCADE)
    product = models.ForeignKey(Product, related_name='reviews', on_delete=models.CASCADE)
    rating = models.PositiveIntegerField(default=1)
    comment = models.TextField(blank=True, null=True)

    class Meta:
        unique_together = ('user', 'product')
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.product.name} - {self.rating}★"
    def get_summary(self):
        return f"{self.rating} stars by {self.user.email}"