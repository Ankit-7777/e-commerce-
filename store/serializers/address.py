from rest_framework import serializers
from store.models import Address


class AddressSerializer(serializers.ModelSerializer):
    user = serializers.HiddenField(default=serializers.CurrentUserDefault())

    class Meta:
        model = Address
        fields = [
            "id", "user", "address_type", "address_line",
            "city", "state", "country", "pincode",
            "is_default", "created_at", "updated_at", "is_deleted"
        ]
        read_only_fields = ["id", "created_at", "updated_at", "is_deleted"]

    def validate_pincode(self, value):
        """Validate Indian pincode format."""
        if not value.isdigit() or len(value) != 6:
            raise serializers.ValidationError("Invalid pincode — must be 6 digits.")
        return value

    def validate(self, attrs):
        """Ensure unique combination of (address_line + pincode) for a user."""
        user = self.context["request"].user
        address_line = attrs.get("address_line")
        pincode = attrs.get("pincode")

        if Address.objects.filter(user=user, address_line=address_line, pincode=pincode).exists():
            raise serializers.ValidationError("This address already exists for you.")

        return attrs

    def create(self, validated_data):
        """Auto-handle default address behavior."""
        user = validated_data["user"]

        if not Address.objects.filter(user=user).exists():
            validated_data["is_default"] = True

        address = Address.objects.create(**validated_data)
        if address.is_default:
            Address.objects.filter(user=user).exclude(id=address.id).update(is_default=False)

        return address

    def update(self, instance, validated_data):
        """Update logic with is_default auto-reset."""
        address = super().update(instance, validated_data)

        if validated_data.get("is_default", False):
            Address.objects.filter(user=instance.user).exclude(id=instance.id).update(is_default=False)

        return address
