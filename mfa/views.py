import secrets
import pyotp
from django.contrib.auth import login
from django.utils import timezone
from django.contrib.auth.hashers import check_password, make_password
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView
from accounts.models import User
from audit.models import LoginEvent
from .models import MFADevice, RecoveryCode


class EnrollMFAView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        secret = pyotp.random_base32()
        device = MFADevice.objects.create(user=request.user, secret=secret, is_confirmed=False)
        uri = pyotp.totp.TOTP(secret).provisioning_uri(name=request.user.email, issuer_name="EnterpriseIAM")
        return Response({"device_id": device.id, "otpauth_url": uri})


class ConfirmMFAView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        device = MFADevice.objects.get(id=request.data.get("device_id"), user=request.user)
        code = request.data.get("code", "")
        if pyotp.TOTP(device.secret).verify(code, valid_window=1):
            device.is_confirmed = True
            device.save(update_fields=["is_confirmed"])
            request.user.mfa_enforced = True
            request.user.save(update_fields=["mfa_enforced"])
            recovery_codes = []
            for _ in range(8):
                c = secrets.token_hex(4)
                recovery_codes.append(c)
                RecoveryCode.objects.create(user=request.user, code_hash=make_password(c))
            return Response({"detail": "MFA enabled", "recovery_codes": recovery_codes})
        return Response({"detail": "Invalid code"}, status=status.HTTP_400_BAD_REQUEST)


class VerifyMFAChallengeView(APIView):
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        user = User.objects.filter(id=request.data.get("user_id"), is_active=True).first()
        if not user:
            return Response({"detail": "Invalid challenge"}, status=status.HTTP_400_BAD_REQUEST)

        code = request.data.get("code", "")
        valid = False
        used_recovery = False

        for device in MFADevice.objects.filter(user=user, is_confirmed=True):
            if pyotp.TOTP(device.secret).verify(code, valid_window=1):
                device.last_used_at = timezone.now()
                device.save(update_fields=["last_used_at"])
                valid = True
                break

        if not valid:
            for rc in RecoveryCode.objects.filter(user=user, used_at__isnull=True):
                if check_password(code, rc.code_hash):
                    rc.used_at = timezone.now()
                    rc.save(update_fields=["used_at"])
                    valid = True
                    used_recovery = True
                    break

        if not valid:
            LoginEvent.objects.create(
                user=user,
                email_attempted=user.email,
                ip_address=request.META.get("REMOTE_ADDR", "0.0.0.0"),
                user_agent=request.META.get("HTTP_USER_AGENT", ""),
                success=False,
                mfa_used=False,
                reason="Invalid MFA",
            )
            return Response({"detail": "Invalid challenge"}, status=status.HTTP_400_BAD_REQUEST)

        login(request, user)
        LoginEvent.objects.create(
            user=user,
            email_attempted=user.email,
            ip_address=request.META.get("REMOTE_ADDR", "0.0.0.0"),
            user_agent=request.META.get("HTTP_USER_AGENT", ""),
            success=True,
            mfa_used=True,
            reason="MFA login" if not used_recovery else "Recovery code login",
        )
        return Response({"detail": "MFA verified"})
