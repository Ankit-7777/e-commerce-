from rest_framework import serializers
from django.db import transaction
from store.models import Order, OrderItem, Address, Product


class OrderItemSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name", read_only=True)
    total_price = serializers.SerializerMethodField()

    class Meta:
        model = OrderItem
        fields = ["id", "product", "product_name", "quantity", "price", "total_price", "created_at", "updated_at", "is_deleted"]
        read_only_fields = ["id", "created_at", "updated_at", "is_deleted",]

    def get_total_price(self, obj):
        return obj.get_total_price()

    def validate_quantity(self, value):
        """Ensure quantity is valid and within stock."""
        product = self.instance.product if self.instance else self.initial_data.get('product')
        if not isinstance(product, Product):
            product = Product.objects.get(id=product)

        if value < 1:
            raise serializers.ValidationError("Quantity must be at least 1.")
        if value > product.stock:
            raise serializers.ValidationError(f"Only {product.stock} units of {product.name} available.")
        return value


class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)
    address = serializers.StringRelatedField()
    total_items = serializers.SerializerMethodField()

    class Meta:
        model = Order
        fields = [
            "id", "user", "address", "total_amount", "status", "payment_status",
            "items", "total_items",  "created_at", "updated_at", "is_deleted"
        ]
        read_only_fields = [
            "id", "user",  "created_at", "updated_at", "is_deleted",
            "total_items", "total_amount",
            "status", "payment_status"
        ]

    def get_total_items(self, obj):
        return obj.items.count()

class OrderCreateSerializer(serializers.ModelSerializer):
    address_id = serializers.PrimaryKeyRelatedField(
        queryset=Address.objects.all(), source="address", write_only=True, required=True
    )
    items = serializers.ListField(
        child=serializers.DictField(), write_only=True, required=False,  # made optional
        help_text="List of items with 'product' and 'quantity'. Example: [{'product': 1, 'quantity': 2}]"
    )

    class Meta:
        model = Order
        fields = ["id", "address_id", "items"]
        read_only_fields = ["id"]

    def validate(self, attrs):
        """Ensure required fields are present."""
        errors = {}
        if "address" not in attrs:
            errors["address_id"] = ["This field is required."]
        # Items can be optional now, cart fallback will handle
        if errors:
            raise serializers.ValidationError(errors)
        return super().validate(attrs)

    def validate_address(self, value):
        user = self.context['request'].user
        if value.user != user:
            raise serializers.ValidationError("You can only use your own addresses.")
        return value

    def validate_items(self, value):
        """Validate each product and quantity if items are provided manually."""
        if not value:
            return value  # no manual items, cart fallback will handle
        for item in value:
            product_id = item.get("product")
            quantity = item.get("quantity", 0)
            if not product_id:
                raise serializers.ValidationError("Each item must include a 'product' ID.")
            if quantity < 1:
                raise serializers.ValidationError("Each item must have a quantity of at least 1.")
            try:
                product = Product.objects.get(id=product_id, is_active=True)
            except Product.DoesNotExist:
                raise serializers.ValidationError(f"Product with ID {product_id} not found or inactive.")
            if quantity > product.stock:
                raise serializers.ValidationError(f"Only {product.stock} units of {product.name} available.")
        return value

    @transaction.atomic
    def create(self, validated_data):
        user = self.context['request'].user
        address = validated_data['address']
        items_data = validated_data.pop('items', [])

        # fallback to cart items if no manual items provided
        if not items_data:
            from store.models import Cart  # import here to avoid circular import
            cart = Cart.objects.filter(user=user).first()
            if not cart or not cart.items.exists():
                raise serializers.ValidationError({"items": ["Cart is empty or missing."]})
            items_data = [{"product": item.product.id, "quantity": item.quantity} for item in cart.items.all()]

        # create order
        order = Order.objects.create(user=user, address=address)
        total_amount = 0

        for item in items_data:
            product = Product.objects.get(id=item['product'])
            quantity = item.get('quantity', 1)  # respects manual quantity
            price = product.price

            OrderItem.objects.create(
                order=order,
                product=product,
                quantity=quantity,
                price=price
            )

            # update total amount
            total_amount += price * quantity

            # optional: reduce stock if desired
            if product.stock >= quantity:
                product.stock -= quantity
                product.save(update_fields=['stock'])

        order.total_amount = total_amount
        order.save(update_fields=['total_amount'])

        # optional: clear cart after order creation
        if not validated_data.get('items'):
            Cart.objects.filter(user=user).delete()

        return order
