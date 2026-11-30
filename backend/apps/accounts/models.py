"""Modele użytkowników, ról oraz klientów (tabele: roles, users, user_roles, clients)."""

from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.core.validators import RegexValidator
from django.db import models
from django.utils import timezone


class Role(models.Model):
    """Rola systemowa (tabela ``roles``)."""

    KLIENT = "Klient"
    RECEPCJONISTA = "Recepcjonista"
    MANAGER = "Manager"

    name = models.CharField("nazwa roli", max_length=50, unique=True)
    description = models.CharField("opis", max_length=255, blank=True)

    class Meta:
        db_table = "roles"
        verbose_name = "Rola"
        verbose_name_plural = "Role"
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class UserManager(BaseUserManager):
    """Menedżer modelu użytkownika oparty na loginie i adresie e-mail."""

    use_in_migrations = True

    def _create_user(self, login, email, password, **extra_fields):
        if not login:
            raise ValueError("Login jest wymagany.")
        if not email:
            raise ValueError("Adres e-mail jest wymagany.")
        email = self.normalize_email(email).lower()
        user = self.model(login=login.strip(), email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, login, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        return self._create_user(login, email, password, **extra_fields)

    def create_superuser(self, login, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superużytkownik musi mieć is_staff=True.")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superużytkownik musi mieć is_superuser=True.")
        user = self._create_user(login, email, password, **extra_fields)
        manager_role, _ = Role.objects.get_or_create(
            name=Role.MANAGER, defaults={"description": "Zarządca obiektu / administrator"}
        )
        UserRole.objects.get_or_create(user=user, role=manager_role)
        return user


class User(AbstractBaseUser, PermissionsMixin):
    """Konto użytkownika systemu (tabela ``users``).

    Rola jest przypisywana przez tabelę pośrednią ``user_roles`` zgodnie z ERD.
    """

    login = models.CharField(
        "login",
        max_length=150,
        unique=True,
        # Nazwa kolumny zgodna z ERD (tabela users.username).
        db_column="username",
        validators=[
            RegexValidator(
                regex=r"^[\w.@+-]+$",
                message="Login może zawierać wyłącznie litery, cyfry oraz znaki @ . + - _",
            )
        ],
    )
    # Kolumna password_hash zgodnie z ERD; hash generuje Django.
    password = models.CharField("hasło", max_length=128, db_column="password_hash")
    email = models.EmailField("adres e-mail", max_length=254, unique=True)
    first_name = models.CharField("imię", max_length=100)
    last_name = models.CharField("nazwisko", max_length=100)
    is_active = models.BooleanField("aktywne", default=True)
    is_staff = models.BooleanField("dostęp do panelu administracyjnego", default=False)
    date_joined = models.DateTimeField("data utworzenia", default=timezone.now)
    roles = models.ManyToManyField(
        Role,
        through="UserRole",
        through_fields=("user", "role"),
        related_name="users",
        verbose_name="role",
        blank=True,
    )

    objects = UserManager()

    USERNAME_FIELD = "login"
    REQUIRED_FIELDS = ["email", "first_name", "last_name"]

    class Meta:
        db_table = "users"
        verbose_name = "Użytkownik"
        verbose_name_plural = "Użytkownicy"
        ordering = ["last_name", "first_name"]
        indexes = [
            models.Index(fields=["email"], name="idx_users_email"),
            models.Index(fields=["is_active"], name="idx_users_active"),
        ]

    def __str__(self) -> str:
        return f"{self.first_name} {self.last_name} ({self.login})".strip()

    # --- Rola / uprawnienia ---------------------------------------------------
    @property
    def role_names(self) -> list[str]:
        return list(self.roles.values_list("name", flat=True))

    @property
    def primary_role(self) -> str:
        names = set(self.role_names)
        if Role.MANAGER in names or self.is_superuser:
            return Role.MANAGER
        if Role.RECEPCJONISTA in names:
            return Role.RECEPCJONISTA
        return Role.KLIENT

    @property
    def is_manager(self) -> bool:
        return self.is_superuser or Role.MANAGER in self.role_names

    @property
    def is_receptionist(self) -> bool:
        return self.primary_role == Role.RECEPCJONISTA

    @property
    def is_reception_staff(self) -> bool:
        return self.is_manager or self.is_receptionist

    @property
    def is_client(self) -> bool:
        return self.primary_role == Role.KLIENT

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}".strip()

    def assign_role(self, role_name: str) -> None:
        """Przypisuje rolę (idempotentnie)."""
        role, _ = Role.objects.get_or_create(name=role_name)
        UserRole.objects.get_or_create(user=self, role=role)


class UserRole(models.Model):
    """Przypisanie roli do użytkownika (tabela ``user_roles``)."""

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="role_links",
        db_column="user_id",
        verbose_name="użytkownik",
    )
    role = models.ForeignKey(
        Role,
        on_delete=models.CASCADE,
        related_name="user_links",
        db_column="role_id",
        verbose_name="rola",
    )
    assigned_at = models.DateTimeField("data nadania", auto_now_add=True)

    class Meta:
        db_table = "user_roles"
        verbose_name = "Przypisanie roli"
        verbose_name_plural = "Przypisania ról"
        unique_together = (("user", "role"),)
        indexes = [models.Index(fields=["role"], name="idx_user_roles_role")]

    def __str__(self) -> str:
        return f"{self.user.login} -> {self.role.name}"


class Client(models.Model):
    """Dane klienta/gościa (tabela ``clients``).

    Klient może posiadać powiązane konto (rejestracja online) albo istnieć
    wyłącznie jako gość recepcji (rezerwacja walk-in).
    """

    user = models.OneToOneField(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="client_profile",
        verbose_name="konto użytkownika",
    )
    first_name = models.CharField("imię", max_length=100)
    last_name = models.CharField("nazwisko", max_length=100)
    email = models.EmailField("adres e-mail", max_length=254)
    phone = models.CharField("telefon", max_length=30)
    address = models.CharField("adres zamieszkania", max_length=255)
    invoice_details = models.CharField(
        "dane do faktury",
        max_length=255,
        blank=True,
        default="",
        # Nazwa kolumny zgodna z ERD (tabela clients.invoice_data).
        db_column="invoice_data",
    )
    created_at = models.DateTimeField("data utworzenia", auto_now_add=True)
    updated_at = models.DateTimeField("data aktualizacji", auto_now=True)

    class Meta:
        db_table = "clients"
        verbose_name = "Klient"
        verbose_name_plural = "Klienci"
        ordering = ["last_name", "first_name"]
        indexes = [
            models.Index(fields=["email"], name="idx_clients_email"),
            models.Index(fields=["phone"], name="idx_clients_phone"),
        ]

    def __str__(self) -> str:
        return f"{self.first_name} {self.last_name} <{self.email}>"

    def is_owned_by(self, user) -> bool:
        return bool(self.user_id and user and user.is_authenticated and self.user_id == user.id)
