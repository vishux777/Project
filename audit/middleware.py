from .models import AuditLog


class AuditMiddleware:
    """Lightweight audit logger for state-changing requests."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if request.method in {"POST", "PUT", "PATCH", "DELETE"} and request.path.startswith("/api/"):
            user = request.user if getattr(request, "user", None) and request.user.is_authenticated else None
            AuditLog.objects.create(
                actor=user,
                action=f"{request.method} {request.path}",
                target=request.path,
                ip_address=request.META.get("REMOTE_ADDR", "0.0.0.0"),
                metadata={"status_code": response.status_code},
            )
        return response
