"""Uprawnienia oparte na rolach z tabeli roles/user_roles."""

from rest_framework import permissions


class IsManager(permissions.BasePermission):
    """Dostęp tylko dla Managera/Administratora."""

    message = "Operacja wymaga uprawnień Managera."

    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.is_manager)


class IsReceptionStaff(permissions.BasePermission):
    """Dostęp dla Recepcjonisty oraz Managera."""

    message = "Operacja wymaga uprawnień Recepcjonisty lub Managera."

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and request.user.is_reception_staff
        )
