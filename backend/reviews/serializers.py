
from rest_framework import serializers
from .models import Review
from catalog.models import Product



from rest_framework import serializers
from .models import Review
from catalog.models import Product


class ReviewSerializer(serializers.ModelSerializer):

    product = serializers.PrimaryKeyRelatedField(
        queryset=Product.objects.all()
    )

    class Meta:
        model = Review
        fields = [
            "id",
            "user",
            "product",
            "rating",
            "title",
            "comment",
            "is_approved",
            "created_at",
            "updated_at",
        ]

        read_only_fields = [
            "id",
            "user",
            "is_approved",
            "created_at",
            "updated_at",
        ]

    def validate(self, attrs):
        user = self.context["request"].user
        product = attrs.get(
            "product",
            getattr(self.instance, "product", None)
        )

        duplicate = Review.objects.filter(
            user=user,
            product=product
        )

        # Exclude the current review during updates.
        if self.instance:
            duplicate = duplicate.exclude(pk=self.instance.pk)

        if duplicate.exists():
            raise serializers.ValidationError({
                "product": "You have already reviewed this product."
            })

        return attrs
