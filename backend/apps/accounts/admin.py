"""Konfiguracja panelu administracyjnego Django."""

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import Client, Role, User, UserRole


@admin.register(Role)
class RoleAdmin(admin.ModelAdmin):
    list_display = ("name", "description")
    search_fields = ("name",)


class UserRoleInline(admin.TabularInline):
    model = UserRole
    extra = 0
    autocomplete_fields = ("role",)


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    """Panel użytkowników oparty na loginie (model ``users``)."""

    ordering = ("last_name", "first_name")
    list_display = ("login", "email", "first_name", "last_name", "primary_role", "is_active", "is_staff")
    list_filter = ("is_active", "is_staff")
    search_fields = ("login", "email", "first_name", "last_name")
    filter_horizontal = ("groups", "user_permissions")
    inlines = (UserRoleInline,)
    fieldsets = (
        (None, {"fields": ("login", "password")}),
        ("Dane osobowe", {"fields": ("first_name", "last_name", "email")}),
        ("Uprawnienia", {"fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions")}),
        ("Daty", {"fields": ("last_login", "date_joined")}),
    )
    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": ("login", "email", "first_name", "last_name", "password1", "password2"),
            },
        ),
    )


@admin.register(UserRole)
class UserRoleAdmin(admin.ModelAdmin):
    list_display = ("user", "role", "assigned_at")
    list_filter = ("role",)
    search_fields = ("user__login", "user__email")


@admin.register(Client)
class ClientAdmin(admin.ModelAdmin):
    list_display = ("first_name", "last_name", "email", "phone", "user")
    search_fields = ("first_name", "last_name", "email", "phone")
    list_select_related = ("user",)
