from django.contrib.auth import login, logout
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken
from audit.models import LoginEvent
from mfa.models import MFADevice
from .serializers import LoginSerializer, RegisterSerializer


class RegisterView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response({"id": str(user.id), "email": user.email}, status=status.HTTP_201_CREATED)


class LoginView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data["user"]

        mfa_required = user.mfa_enforced or MFADevice.objects.filter(user=user, is_confirmed=True).exists()
        if mfa_required:
            LoginEvent.objects.create(
                user=user,
                email_attempted=user.email,
                ip_address=request.META.get("REMOTE_ADDR", "0.0.0.0"),
                user_agent=request.META.get("HTTP_USER_AGENT", ""),
                success=False,
                mfa_used=False,
                reason="MFA challenge required",
            )
            return Response({"detail": "MFA_REQUIRED", "user_id": str(user.id)}, status=status.HTTP_202_ACCEPTED)

        login(request, user)
        refresh = RefreshToken.for_user(user)
        LoginEvent.objects.create(
            user=user,
            email_attempted=user.email,
            ip_address=request.META.get("REMOTE_ADDR", "0.0.0.0"),
            user_agent=request.META.get("HTTP_USER_AGENT", ""),
            success=True,
            mfa_used=False,
            reason="Password login",
        )
        return Response({"access": str(refresh.access_token), "refresh": str(refresh)})


class LogoutView(APIView):
    def post(self, request):
        logout(request)
        return Response(status=status.HTTP_204_NO_CONTENT)
