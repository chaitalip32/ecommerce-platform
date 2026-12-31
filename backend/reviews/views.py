
from rest_framework import viewsets, permissions
from rest_framework.exceptions import PermissionDenied

from .models import Review
from .serializers import ReviewSerializer
from django.db.models import Q
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework import status

class ReviewViewSet(viewsets.ModelViewSet):
    serializer_class = ReviewSerializer
    permission_classes = [permissions.IsAuthenticatedOrReadOnly]

    def get_queryset(self):
        user = self.request.user

        if not user.is_authenticated:
            queryset = Review.objects.filter(is_approved=True)
        else:
            queryset = Review.objects.filter(
                Q(is_approved=True) | Q(user=user)
            )

        product_id = self.request.query_params.get("product")

        if product_id:
            queryset = queryset.filter(product_id=product_id)

        return queryset

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

    def perform_update(self, serializer):
        review = self.get_object()

        if review.user != self.request.user:
            raise PermissionDenied(
                "You can only update your own reviews."
            )

        serializer.save()

    def perform_destroy(self, instance):
        if instance.user != self.request.user:
            raise PermissionDenied(
                "You can only delete your own reviews."
            )

        instance.delete()

    @action(
        detail=True,
        methods=["patch"],
        permission_classes=[permissions.IsAdminUser],
        url_path="approve"
    )
    def approve(self, request, pk=None):
        review = self.get_object()

        review.is_approved = True
        review.save(update_fields=["is_approved", "updated_at"])

        return Response(
            {
                "message": "Review approved successfully.",
                "review_id": review.id,
                "is_approved": review.is_approved
            },
            status=status.HTTP_200_OK
        )

    @action(
        detail=True,
        methods=["patch"],
        permission_classes=[permissions.IsAdminUser],
        url_path="reject"
    )
    def reject(self, request, pk=None):
        review = self.get_object()

        review.is_approved = False
        review.save(update_fields=["is_approved", "updated_at"])

        return Response(
            {
                "message": "Review rejected successfully.",
                "review_id": review.id,
                "is_approved": review.is_approved
            },
            status=status.HTTP_200_OK
        )