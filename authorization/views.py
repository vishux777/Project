from rest_framework import permissions
from rest_framework.response import Response
from rest_framework.views import APIView
from .models import UserRole


class MyRolesView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        roles = UserRole.objects.filter(user=request.user).select_related("role")
        return Response({"roles": [{"role": r.role.name, "scope": r.scope} for r in roles]})
