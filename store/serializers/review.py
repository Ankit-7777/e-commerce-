from rest_framework import serializers
from store.models import Review, Product


class ReviewSerializer(serializers.ModelSerializer):
    user_email = serializers.EmailField(source="user.email", read_only=True)
    product_name = serializers.CharField(source="product.name", read_only=True)
    product_id = serializers.PrimaryKeyRelatedField(
        queryset=Product.objects.filter(is_active=True),
        write_only=True,
        source="product"
    )

    class Meta:
        model = Review
        fields = [
            "id", "user_email", "product_name", "product_id",
            "rating", "comment", "created_at"
        ]
        read_only_fields = ["id", "user_email", "product_name", "created_at"]

    def validate_rating(self, value):
        if not (1 <= value <= 5):
            raise serializers.ValidationError("Rating must be between 1 and 5.")
        return value

    def validate_comment(self, value):
        value = value.strip()
        if len(value) < 10:
            raise serializers.ValidationError("Comment must be at least 10 characters.")
        return value

    def validate(self, attrs):
        user = self.context["request"].user
        product = attrs.get("product")
        if Review.objects.filter(user=user, product=product).exists():
            raise serializers.ValidationError("You have already reviewed this product.")
        return attrs

    def create(self, validated_data):
        validated_data["user"] = self.context["request"].user
        return super().create(validated_data)

    def update(self, instance, validated_data):
        instance.rating = validated_data.get("rating", instance.rating)
        instance.comment = validated_data.get("comment", instance.comment).strip()
        instance.save(update_fields=["rating", "comment"])
        return instance
