from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("secure-admin/", admin.site.urls),
    path("api/accounts/", include("accounts.urls")),
    path("api/mfa/", include("mfa.urls")),
    path("api/authorization/", include("authorization.urls")),
    path("api/audit/", include("audit.urls")),
    path("", include("sessions_app.urls")),
]
