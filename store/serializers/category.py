from rest_framework import serializers
from django.utils.text import slugify
from store.models import Category


class CategorySerializer(serializers.ModelSerializer):
    slug = serializers.SlugField(required=False)

    class Meta:
        model = Category
        fields = ["id", "name", "slug", "description", "created_at"]
        read_only_fields = ["id", "created_at"]

    def validate_name(self, value):
        value = value.strip()
        if len(value) < 3:
            raise serializers.ValidationError("Category name must be at least 3 characters long.")
        if Category.objects.filter(name__iexact=value).exclude(id=getattr(self.instance, 'id', None)).exists():
            raise serializers.ValidationError("Category with this name already exists.")
        return value

    def validate_slug(self, value):
        if Category.objects.filter(slug=value).exclude(id=getattr(self.instance, 'id', None)).exists():
            raise serializers.ValidationError("Slug must be unique.")
        return value

    def create(self, validated_data):
        if not validated_data.get("slug"):
            validated_data["slug"] = slugify(validated_data["name"])
        return super().create(validated_data)

    def update(self, instance, validated_data):
        if "name" in validated_data:
            instance.slug = slugify(validated_data["name"])
        return super().update(instance, validated_data)
