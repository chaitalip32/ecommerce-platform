from rest_framework import generics, permissions, viewsets, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework.views import APIView
from django.db import transaction
from .models import Address
from .serializers import(
    RegisterSerializer,
    ProfileSerializer,
    AddressSerializer
)

from rest_framework_simplejwt.views import TokenObtainPairView
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from cart.services import merge_guest_cart

# 1. Customer Registration
class RegisterView(generics.CreateAPIView):
    serializer_class = RegisterSerializer
    permission_classes = [permissions.AllowAny]

class LogoutView(APIView):
    permission_classes = [IsAuthenticated]
    def post(self,request):
        refresh_token = request.data.get("refresh")

        if not refresh_token:
            return Response(
                {"error":"Refresh token is required."},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            token = RefreshToken(refresh_token)
            token.blacklist()
            return Response(
                {"message":"Successfully logged out."},
                status=status.HTTP_200_OK
            )
        except TokenError:
            return Response(
                {"error":"Invalid or expired refresh token."},
                status=status.HTTP_400_BAD_REQUEST
            )

class ProfileView(generics.RetrieveUpdateAPIView):
    serializer_class = ProfileSerializer
    permission_classes = [IsAuthenticated]

    def get_object(self):
        return self.request.user

class AddressViewSet(viewsets.ModelViewSet):
    serializer_class = AddressSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Address.objects.filter(user=self.request.user)

    @transaction.atomic
    def perform_create(self, serializer):
        user = self.request.user

        is_first_address = not Address.objects.filter(user=user).exists()
        is_default = serializer.validated_data.get("is_default", False)

        # First address automatically becomes default
        if is_first_address:
            serializer.save(user=user, is_default=True)
            return

        # If the customer selects this address as default,
        # unset the previous default address
        if is_default:
            Address.objects.filter(
                user=user,
                is_default=True
            ).update(is_default=False)

        serializer.save(user=user)

    @transaction.atomic
    def perform_update(self, serializer):
        user = self.request.user
        address = self.get_object()

        is_default = serializer.validated_data.get(
            "is_default",
            address.is_default
        )

        if is_default:
            Address.objects.filter(
                user=user,
                is_default=True
            ).exclude(
                pk=address.pk
            ).update(is_default=False)

        serializer.save()
        
class CustomTokenObtainPairSerializer(TokenObtainPairSerializer):

    def validate(self, attrs):

        # Generate access and refresh tokens normally
        data = super().validate(attrs)

        # Get the current request.
        request = self.context["request"]

        # Get the guest session key before it is lost
        session_key = request.session.session_key

        # Merge guest cart after successful authentication
        cart_merge = merge_guest_cart(
            user=self.user,
            session_key=session_key,
        )

        # Include merge information in the login response
        data["cart_merge"] = cart_merge

        return data

class CustomTokenObtainPairView(TokenObtainPairView):
    serializer_class = CustomTokenObtainPairSerializer 