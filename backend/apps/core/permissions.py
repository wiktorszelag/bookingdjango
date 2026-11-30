"""Uprawnienia oparte na rolach systemowych (tabela roles / user_roles)."""

from rest_framework import permissions


class IsManager(permissions.BasePermission):
    """Dostęp tylko dla Managera/Administratora."""

    message = "Operacja wymaga uprawnień Managera."

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.is_manager)


class IsReceptionStaff(permissions.BasePermission):
    """Dostęp dla Recepcjonisty oraz Managera (personel obsługi obiektu)."""

    message = "Operacja wymaga uprawnień Recepcjonisty lub Managera."

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and user.is_reception_staff)


class IsAuthenticatedOrReadOnly(permissions.BasePermission):
    """Publiczny odczyt, zapis tylko dla zalogowanych."""

    def has_permission(self, request, view):
        if request.method in permissions.SAFE_METHODS:
            return True
        return bool(request.user and request.user.is_authenticated)


class IsOwnerOrStaff(permissions.BasePermission):
    """Dostęp dla właściciela zasobu (klienta) lub personelu hotelu."""

    message = "Brak uprawnień do tego zasobu."

    def has_object_permission(self, request, view, obj):
        user = request.user
        if not user or not user.is_authenticated:
            return False
        if user.is_reception_staff:
            return True
        return getattr(obj, "is_owned_by", lambda _user: False)(user)
