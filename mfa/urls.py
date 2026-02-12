from django.urls import path
from .views import ConfirmMFAView, EnrollMFAView, VerifyMFAChallengeView

urlpatterns = [
    path("enroll/", EnrollMFAView.as_view(), name="mfa_enroll"),
    path("confirm/", ConfirmMFAView.as_view(), name="mfa_confirm"),
    path("verify/", VerifyMFAChallengeView.as_view(), name="mfa_verify"),
]
