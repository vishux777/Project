from django.urls import path
from .views import MyRolesView

urlpatterns = [
    path("my-roles/", MyRolesView.as_view(), name="my_roles"),
]
