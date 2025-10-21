from rest_framework import serializers
from django.utils.text import slugify
from store.models import Product, Category


class ProductSerializer(serializers.ModelSerializer):
    category = serializers.StringRelatedField(read_only=True)
    category_id = serializers.PrimaryKeyRelatedField(
        queryset=Category.objects.all(), write_only=True, source='category', required=True
    )
    is_active = serializers.BooleanField(default=True)

    name = serializers.CharField(required=True, min_length=3)
    description = serializers.CharField(required=True)
    price = serializers.DecimalField(required=True, max_digits=10, decimal_places=2)
    stock = serializers.IntegerField(required=True, min_value=0)

    class Meta:
        model = Product
        fields = [
            "id", "name", "slug", "description", "price", "stock",
            "image", "category", "category_id", "is_active", "created_at", "updated_at", "is_deleted"
        ]
        read_only_fields = ["id", "slug", "created_at", "updated_at", "is_deleted", "category"]

    def validate_name(self, value):
        return value.strip()

    def validate_price(self, value):
        if value < 0:
            raise serializers.ValidationError("Price must be non-negative.")
        return round(value, 2)

    def validate_stock(self, value):
        if value < 0:
            raise serializers.ValidationError("Stock must be non-negative.")
        return value

    def validate_slug(self, value):
        if Product.objects.filter(slug=value).exists():
            raise serializers.ValidationError("Slug already exists.")
        return value

    def validate(self, attrs):
        if attrs.get('price', 0) == 0:
            attrs['is_active'] = False
        return attrs

    # Auto-generate slug if not provided
    def create(self, validated_data):
        if not validated_data.get('slug'):
            validated_data['slug'] = slugify(validated_data['name'])
        return super().create(validated_data)

    def update(self, instance, validated_data):
        if 'name' in validated_data:
            instance.slug = slugify(validated_data['name'])
        return super().update(instance, validated_data)
