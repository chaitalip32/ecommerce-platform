from rest_framework import serializers
from .models import User, Address

class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(
        write_only = True,
        min_length = 8
    )

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "first_name",
            "last_name",
            "phone",
            "password",
        ]

    def create(self, validated_data):
        password = validated_data.pop("password")

        user = User.objects.create_user(
            password=password,
            **validated_data
        )

        return user
class ProfileSerializer(serializers.ModelSerializer):

    class Meta:
        model = User
        fields =[
            "id",
            "email",
            "first_name",
            "last_name",
            "phone"
        ]

        read_only_fields = ["id"]

class AddressSerializer(serializers.ModelSerializer):

    class Meta:
        model = Address
        fields = "__all__"

        read_only_fields = [
            "id",
            "user",
            "created_at",
            "updated_at",
        ]

    def validate(self, attrs):
        user = self.context["request"].user

        address_line_1 = attrs.get(
            "address_line_1",
            getattr(self.instance, "address_line_1", None)
        )

        city = attrs.get(
            "city",
            getattr(self.instance, "city", None)
        )

        postal_code = attrs.get(
            "postal_code",
            getattr(self.instance, "postal_code", None)
        )

        duplicate = Address.objects.filter(
            user=user,
            address_line_1__iexact=address_line_1,
            city__iexact=city,
            postal_code=postal_code,
        )

        if self.instance:
            duplicate = duplicate.exclude(pk=self.instance.pk)

        if duplicate.exists():
            raise serializers.ValidationError(
                "This address already exists in your account."
            )

        return attrs