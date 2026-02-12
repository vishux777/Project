from django.contrib import admin
from .models import AuditLog, LoginEvent

admin.site.register(AuditLog)
admin.site.register(LoginEvent)
