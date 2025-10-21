from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status, permissions
from rest_framework.exceptions import ValidationError
from django.contrib.auth import authenticate
from django.db import transaction
from rest_framework.permissions import IsAuthenticated
from rest_framework_simplejwt.authentication import JWTAuthentication
from store.serializers import (
    EmailRegistrationSerializer,
    UserChangePasswordSerializer,
    SendPasswordResetEmailSerializer,
    UserPasswordResetSerializer,
    UserProfileSerializer
)
from store.models import User
from store.utils.tokens import get_tokens_for_user 



class EmailAuthAPI(APIView):
    permission_classes = [permissions.AllowAny]
    authentication_classes = []

    def post(self, request, *args, **kwargs):
        action = (request.query_params.get("action") or "").strip().lower()
        if action == "login":
            return self.email_login(request)
        if action in {"register-email", "register"}:
            return self.email_register(request)
        return Response(
            {"error": "Invalid action. Use ?action=login or ?action=register-email"},
            status=status.HTTP_400_BAD_REQUEST,
        )

    def email_login(self, request):
        email = request.data.get("email")
        password = request.data.get("password")

        if not email or not password:
            return Response(
                {"error": "Email and password are required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        user = authenticate(email=email, password=password)
        if not user:
            return Response({"error": "Invalid credentials."}, status=status.HTTP_401_UNAUTHORIZED)
        if not user.is_active:
            return Response({"error": "Account is inactive."}, status=status.HTTP_403_FORBIDDEN)

        tokens = get_tokens_for_user(user)

        return Response(
            {
                "message": "Login successful",
                "token": tokens,
                "user": {"id": user.id, "email": user.email},
            },
            status=status.HTTP_200_OK,
        )

    def email_register(self, request):
        serializer = EmailRegistrationSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)

        with transaction.atomic():
            user = serializer.save()

        tokens = get_tokens_for_user(user)

        return Response(
            {
                "message": "Registration successful!",
                "token": tokens,
                "user_detail": serializer.data,
            },
            status=status.HTTP_201_CREATED,
        )



class UserUpdateView(APIView):
    permission_classes = [IsAuthenticated]
    authentication_classes = [JWTAuthentication]

    def patch(self, request):
        serializer = UserProfileSerializer(request.user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data, status=status.HTTP_200_OK)



class UserChangePasswordView(APIView):
    permission_classes = [IsAuthenticated]
    authentication_classes = [JWTAuthentication]

    def post(self, request):
        serializer = UserChangePasswordSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response({"message": "Password changed successfully"}, status=status.HTTP_200_OK)


class SendPasswordResetEmailView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = SendPasswordResetEmailSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response({"message": "Password reset link sent."}, status=status.HTTP_200_OK)


class UserPasswordResetView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request, uid, token):
        serializer = UserPasswordResetSerializer(data=request.data, context={"uid": uid, "token": token})
        serializer.is_valid(raise_exception=True)
        return Response({"message": "Password reset successfully"}, status=status.HTTP_200_OK)
