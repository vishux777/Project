from django.contrib import admin
from .models import MFADevice, RecoveryCode

admin.site.register(MFADevice)
admin.site.register(RecoveryCode)
