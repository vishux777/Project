from rest_framework import permissions
from rest_framework.response import Response
from rest_framework.views import APIView
from .models import AuditLog, LoginEvent


class LoginEventsView(APIView):
    permission_classes = [permissions.IsAdminUser]

    def get(self, request):
        events = LoginEvent.objects.all()[:100]
        data = [
            {
                "email": e.email_attempted,
                "ip": e.ip_address,
                "success": e.success,
                "mfa_used": e.mfa_used,
                "reason": e.reason,
                "created_at": e.created_at,
            }
            for e in events
        ]
        return Response(data)


class AuditLogsView(APIView):
    permission_classes = [permissions.IsAdminUser]

    def get(self, request):
        logs = AuditLog.objects.all()[:200]
        return Response(
            [
                {
                    "action": l.action,
                    "target": l.target,
                    "ip": l.ip_address,
                    "created_at": l.created_at,
                }
                for l in logs
            ]
        )
