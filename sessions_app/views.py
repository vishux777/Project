from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.sessions.models import Session
from django.db.models import Count
from django.shortcuts import render
from audit.models import LoginEvent


@staff_member_required
def security_dashboard(request):
    failed_logins = LoginEvent.objects.filter(success=False).order_by("-created_at")[:20]
    recent_success = LoginEvent.objects.filter(success=True).order_by("-created_at")[:20]
    lockout_candidates = (
        LoginEvent.objects.filter(success=False)
        .values("email_attempted")
        .annotate(total=Count("id"))
        .order_by("-total")[:10]
    )
    context = {
        "active_sessions": Session.objects.count(),
        "failed_logins": failed_logins,
        "recent_success": recent_success,
        "lockout_candidates": lockout_candidates,
    }
    return render(request, "dashboard/security_dashboard.html", context)
