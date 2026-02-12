from django.urls import path
from .views import AuditLogsView, LoginEventsView

urlpatterns = [
    path("login-events/", LoginEventsView.as_view(), name="login_events"),
    path("logs/", AuditLogsView.as_view(), name="audit_logs"),
]
