# Enterprise IAM (Django)

Production-oriented IAM starter with:
- Custom user model
- Registration + login APIs
- MFA enrollment/challenge verification
- RBAC role mapping
- Login history + audit middleware
- Admin security dashboard
- JWT + OAuth provider configuration
- Brute-force lockouts (django-axes)

## Quick start

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
export DJANGO_SETTINGS_MODULE=iam_platform.settings.dev
python manage.py makemigrations
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

## Core endpoints
- `POST /api/accounts/register/`
- `POST /api/accounts/login/`
- `POST /api/mfa/enroll/`
- `POST /api/mfa/confirm/`
- `POST /api/mfa/verify/`
- `GET /api/authorization/my-roles/`
- `GET /api/audit/login-events/` (admin)
- `GET /api/audit/logs/` (admin)
- `GET /dashboard/` (staff)
