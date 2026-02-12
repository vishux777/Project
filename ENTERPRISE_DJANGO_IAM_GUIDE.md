# Enterprise IAM System in Django (Production-Ready Blueprint)

This guide walks you through building an **Enterprise Identity & Access Management (IAM)** platform with Django and Django REST Framework, with security controls expected in real companies.

---

## 0) Architecture & Security Baseline

Before coding, decide architecture:

- **Apps**: `accounts`, `authn` (authentication), `authorization` (RBAC), `audit`, `core`.
- **DB**: PostgreSQL (never SQLite for production IAM).
- **Cache/queues**: Redis + Celery for OTP delivery, risk scoring, async logging.
- **Secrets**: environment variables (never commit secrets).
- **Protocols**: HTTPS-only, secure cookies, CSRF enforcement, strict headers.
- **Identity model**: custom user model with immutable UUID, email-as-username.

Recommended stack:

- Django
- djangorestframework
- django-allauth + social-auth
- django-otp / pyotp
- django-axes (brute-force defense)
- django-simple-history or custom audit middleware
- djangorestframework-simplejwt

---

## 1) Project Setup with Virtual Environment

### Terminal commands

```bash
mkdir enterprise_iam && cd enterprise_iam
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip wheel setuptools

pip install django djangorestframework psycopg2-binary python-dotenv \
  django-otp qrcode pyotp django-axes \
  djangorestframework-simplejwt django-allauth django-cors-headers \
  celery redis
```

### Security practices

- Pin versions in `requirements.txt` using `pip freeze > requirements.txt` and later lock with `pip-tools`/Poetry.
- Run dependency scans (`pip-audit`, `safety`) in CI.
- Use separate `.env` files per environment and managed secret store in production.

---

## 2) Django Project and App Structure

### Terminal commands

```bash
django-admin startproject iam_platform .
python manage.py startapp accounts
python manage.py startapp authorization
python manage.py startapp audit
python manage.py startapp mfa
python manage.py startapp sessions_app
```

### Suggested structure

```text
iam_platform/
  settings/
    base.py
    dev.py
    prod.py
accounts/
authorization/
audit/
mfa/
sessions_app/
```

### Why this matters

- Separate settings by environment to avoid accidentally running insecure defaults in production.
- Split by security domain (authentication, authorization, auditability) for clean compliance boundaries.

---

## 3) Custom User Model

Create custom model **before first migration**.

### `accounts/models.py`

```python
import uuid
from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin, BaseUserManager
from django.db import models


class UserManager(BaseUserManager):
    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("Email is required")
        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)
        return self.create_user(email, password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField(unique=True, db_index=True)
    first_name = models.CharField(max_length=100, blank=True)
    last_name = models.CharField(max_length=100, blank=True)

    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    must_rotate_password = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    def __str__(self):
        return self.email
```

### `iam_platform/settings/base.py`

```python
AUTH_USER_MODEL = "accounts.User"
```

### Commands

```bash
python manage.py makemigrations
python manage.py migrate
python manage.py createsuperuser
```

### Security notes

- UUID avoids predictable user IDs.
- Email login reduces username enumeration complexity in enterprise workflows.

---

## 4) Secure Login & Registration

Use Django forms or DRF serializers with strict validation.

### Key controls

- CSRF protection on session auth views.
- Generic auth error messages (“Invalid credentials”) to prevent user enumeration.
- Email verification before account activation.
- Rate-limit registration and login endpoints.

### Example security settings

```python
# settings/base.py
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"
SECURE_SSL_REDIRECT = True
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
X_FRAME_OPTIONS = "DENY"
SECURE_BROWSER_XSS_FILTER = True
SECURE_CONTENT_TYPE_NOSNIFF = True
```

---

## 5) Multi-Factor Authentication (2FA/OTP)

Implement TOTP (RFC 6238) with backup recovery codes.

### Model sketch (`mfa/models.py`)

```python
class MFADevice(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    secret = models.CharField(max_length=64)  # encrypted at rest
    is_confirmed = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
```

### Flow

1. User authenticates with password.
2. If MFA enabled, server issues “pending_mfa” challenge.
3. User submits TOTP.
4. Verify with `pyotp.TOTP(secret).verify(code, valid_window=1)`.
5. Mark authentication context as MFA-verified.

### Best practices

- Encrypt TOTP secrets in DB (field-level encryption / KMS).
- Support recovery codes (hashed like passwords).
- Enforce MFA for privileged roles.

---

## 6) Role-Based Access Control (RBAC)

Use Django Groups + Permissions for baseline; add role model for enterprise mapping.

### Design

- `Role` table (`name`, `description`, `is_system_role`).
- `RolePermission` maps roles to granular permissions.
- `UserRole` assigns role scoped by tenant/business unit if needed.

### Authorization pattern

- Use decorators/classes for endpoint-level checks.
- Keep authorization checks server-side only.
- Log all access denials for threat analytics.

---

## 7) Session Management

Use server-side session storage with short idle timeout.

### Settings recommendations

```python
SESSION_ENGINE = "django.contrib.sessions.backends.cached_db"
SESSION_COOKIE_AGE = 60 * 30  # 30 min
SESSION_EXPIRE_AT_BROWSER_CLOSE = True
SESSION_SAVE_EVERY_REQUEST = True
```

### Controls

- Rotate session ID on login (`django.contrib.auth.login()` handles).
- Revoke all sessions on password reset or suspicious event.
- Limit concurrent sessions per user for high-risk roles.

---

## 8) Login History & Device Tracking

Capture IP, user-agent, geo, ASN, success/failure, MFA status.

### Example model (`audit/models.py`)

```python
class LoginEvent(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    email_attempted = models.EmailField()
    ip_address = models.GenericIPAddressField()
    user_agent = models.TextField()
    device_fingerprint = models.CharField(max_length=255, blank=True)
    success = models.BooleanField(default=False)
    mfa_used = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
```

### Best practices

- Store raw event stream append-only.
- Alert on impossible travel / new device / repeated failure bursts.

---

## 9) Brute-force Protection

Use `django-axes` for lockout + monitoring.

### Commands

```bash
pip install django-axes
```

### Settings

```python
INSTALLED_APPS += ["axes"]
MIDDLEWARE = ["axes.middleware.AxesMiddleware", *MIDDLEWARE]
AUTHENTICATION_BACKENDS = [
    "axes.backends.AxesBackend",
    "django.contrib.auth.backends.ModelBackend",
]
AXES_FAILURE_LIMIT = 5
AXES_COOLOFF_TIME = 1  # hour
AXES_LOCKOUT_CALLABLE = "axes.helpers.lockout_response"
```

### Best practices

- Combine with IP reputation + WAF.
- Use progressive delays plus temporary lockout; avoid permanent lockouts without support path.

---

## 10) Password Policy

Enforce strong policy beyond Django defaults.

### Settings

```python
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 14}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
```

### Enterprise controls

- Check password against breached lists (HIBP k-anonymity API).
- Rotate credentials on compromise signals (not arbitrary periodic forced resets for all).
- Store hash with modern hasher (Argon2 preferred):

```python
PASSWORD_HASHERS = ["django.contrib.auth.hashers.Argon2PasswordHasher", ...]
```

---

## 11) JWT Authentication API

Use access + refresh tokens for API clients.

### Install & configure

```python
INSTALLED_APPS += ["rest_framework"]
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ),
}
from datetime import timedelta
SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=10),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=1),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
}
```

### URL routes

```python
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView
urlpatterns = [
    path("api/token/", TokenObtainPairView.as_view()),
    path("api/token/refresh/", TokenRefreshView.as_view()),
]
```

### Security notes

- Keep JWT in HttpOnly secure cookies for browser clients.
- Maintain token revocation list for compromise events.

---

## 12) OAuth (Google/GitHub) Login

Use `django-allauth`.

### Commands

```bash
pip install django-allauth
```

### Core setup

```python
INSTALLED_APPS += [
    "django.contrib.sites",
    "allauth",
    "allauth.account",
    "allauth.socialaccount",
    "allauth.socialaccount.providers.google",
    "allauth.socialaccount.providers.github",
]
SITE_ID = 1
ACCOUNT_EMAIL_VERIFICATION = "mandatory"
ACCOUNT_AUTHENTICATION_METHOD = "email"
ACCOUNT_EMAIL_REQUIRED = True
```

### Best practices

- Allowlist verified domains for enterprise orgs.
- Enforce MFA post-social-login for privileged access.
- Store minimal provider data and comply with privacy requirements.

---

## 13) Audit Logs

Critical for SOC2/ISO27001 and incident response.

### What to log

- User lifecycle: create, disable, delete.
- Auth events: login success/failure, MFA enrollment/reset.
- Permission changes: role grants/revokes.
- Sensitive data access attempts.

### Requirements

- Immutable/write-once strategy where possible.
- Tamper-evident hashing/signing for high assurance.
- Time sync with NTP and UTC timestamps.

---

## 14) Admin Dashboard

Build secured security-operations views:

- Active sessions by user.
- Failed login trends.
- Locked accounts.
- Recent role changes.
- High-risk login alerts.

### Hardening admin

- Restrict admin by IP and VPN.
- Enforce MFA for all admin accounts.
- Disable default `/admin` path via reverse proxy mapping if policy requires obscurity-in-depth.

---

## 15) Deployment (Production)

### Reference stack

- Gunicorn + Nginx
- PostgreSQL
- Redis
- Celery workers
- Docker/Kubernetes optional
- Cloud WAF + managed TLS certs

### Minimal deployment checklist

1. `DEBUG=False`, strict `ALLOWED_HOSTS`.
2. Secrets from manager (Vault/AWS SM/GCP Secret Manager).
3. TLS 1.2+ only, secure ciphers.
4. DB backups + restore drills.
5. Centralized logs (ELK/Datadog/Splunk).
6. Monitoring + alerts (latency, auth failures, lockouts, OTP failures).
7. CI/CD with SAST, dependency scan, migrations gate.
8. Incident response runbooks.

---

## Suggested Implementation Order for a Real Company

1. Foundation: custom user model + secure settings + PostgreSQL.
2. Core auth: registration/login/email verification.
3. MFA + recovery flow.
4. RBAC + admin role governance.
5. Audit logs + login telemetry.
6. Brute-force controls + anomaly detection.
7. JWT API + service-to-service auth boundaries.
8. OAuth federation.
9. Security testing (DAST, penetration testing).
10. Production rollout with canary release.

---

## Validation Commands (Local)

```bash
python manage.py check --deploy
python manage.py test
python manage.py makemigrations --check --dry-run
pip-audit
bandit -r .
```

If you want, next I can generate a **full starter codebase** (models, serializers, views, URLs, middleware, Celery tasks, and Docker files) in a phased implementation.
