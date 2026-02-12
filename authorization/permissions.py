from rest_framework.permissions import BasePermission
from .models import UserRole


class HasRole(BasePermission):
    required_role = None

    def has_permission(self, request, view):
        role_name = getattr(view, "required_role", self.required_role)
        if not role_name or not request.user.is_authenticated:
            return False
        return UserRole.objects.filter(user=request.user, role__name=role_name).exists()
