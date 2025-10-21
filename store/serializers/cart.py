from rest_framework import serializers
from store.models import Cart, CartItem, Product
from django.core.exceptions import ObjectDoesNotExist, ValidationError


class CartItemSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name", read_only=True)
    product_price = serializers.DecimalField(source="product.price", read_only=True, max_digits=10, decimal_places=2)
    total_price = serializers.SerializerMethodField()

    class Meta:
        model = CartItem
        fields = ["id", "product", "product_name", "product_price", "quantity", "total_price", "is_deleted"]
        read_only_fields = ["id", "product_name", "product_price", "total_price"]

    def get_total_price(self, obj):
        return obj.get_total_price()

    def validate_product(self, value):
        if not value:
            raise serializers.ValidationError("Product must be provided.")
        if value.stock <= 0:
            raise serializers.ValidationError(f"{value.name} is out of stock.")
        return value

    def validate_quantity(self, value):
        if value < 1:
            raise serializers.ValidationError("Quantity must be at least 1.")
        product = self.initial_data.get("product") or getattr(self.instance, "product_id", None)
        try:
            product_obj = Product.objects.get(id=product)
        except Product.DoesNotExist:
            raise serializers.ValidationError("Product does not exist.")
        if value > product_obj.stock:
            raise serializers.ValidationError(f"Only {product_obj.stock} units of {product_obj.name} available.")
        return value

    def validate(self, attrs):
        product = attrs.get("product") or getattr(self.instance, "product", None)
        quantity = attrs.get("quantity") or getattr(self.instance, "quantity", 1)
        if product and quantity > product.stock:
            raise serializers.ValidationError(f"Cannot add {quantity} units. Only {product.stock} available.")
        return attrs


class CartSerializer(serializers.ModelSerializer):
    items = CartItemSerializer(many=True, read_only=True)
    total_cart_value = serializers.SerializerMethodField()

    class Meta:
        model = Cart
        fields = ["id", "user", "items", "total_cart_value"]
        read_only_fields = ["id", "user"]

    def get_total_cart_value(self, obj):
        total = sum(item.get_total_price() for item in obj.items.filter(is_deleted=False))
        return total
