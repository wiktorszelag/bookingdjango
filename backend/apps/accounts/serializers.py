"""Serializatory kont, ról, klientów oraz personelu."""

import re
import secrets
import string

from django.contrib.auth import password_validation
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from rest_framework import serializers

from .models import Client, Role, User, UserRole


def user_payload(user: User) -> dict:
    """Reprezentacja użytkownika zgodna z oczekiwaniami frontendu."""
    profile = getattr(user, "client_profile", None)
    return {
        "id": user.id,
        "email": user.email,
        "login": user.login,
        "imie": user.first_name,
        "nazwisko": user.last_name,
        "telefon": profile.phone if profile else "",
        "adres": profile.address if profile else "",
        "daneFaktury": profile.invoice_details if profile else "",
        "rola": user.primary_role,
        "role": user.role_names,
        "czyAktywny": user.is_active,
    }


def generate_login(base: str) -> str:
    """Tworzy unikalny login na podstawie adresu e-mail."""
    local = re.sub(r"[^a-zA-Z0-9._+-]", "", (base or "klient").split("@")[0]).lower()
    local = local or "klient"
    candidate = local
    suffix = 1
    while User.objects.filter(login__iexact=candidate).exists():
        suffix += 1
        candidate = f"{local}{suffix}"
    return candidate


def validate_password_strength(password: str, user=None) -> str:
    try:
        password_validation.validate_password(password, user)
    except DjangoValidationError as exc:
        raise serializers.ValidationError({"password": list(exc.messages)})
    return password


class ClientSerializer(serializers.ModelSerializer):
    """Dane klienta w formacie używanym przez interfejs (imie, nazwisko...)."""

    imie = serializers.CharField(source="first_name")
    nazwisko = serializers.CharField(source="last_name")
    telefon = serializers.CharField(source="phone", allow_blank=True)
    adres = serializers.CharField(source="address", allow_blank=True)
    daneFaktury = serializers.CharField(
        source="invoice_details", allow_blank=True, required=False
    )

    class Meta:
        model = Client
        fields = ["id", "imie", "nazwisko", "email", "telefon", "adres", "daneFaktury"]
        read_only_fields = ["id"]


class RegisterSerializer(serializers.Serializer):
    """Rejestracja publiczna - zawsze tworzy konto klienta."""

    imie = serializers.CharField(max_length=100)
    nazwisko = serializers.CharField(max_length=100)
    email = serializers.EmailField(max_length=254)
    telefon = serializers.CharField(max_length=30)
    adres = serializers.CharField(max_length=255)
    daneFaktury = serializers.CharField(
        max_length=255, required=False, allow_blank=True, default=""
    )
    password = serializers.CharField(write_only=True, min_length=8, max_length=128)

    def validate_email(self, value: str) -> str:
        email = value.strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise serializers.ValidationError(
                "Konto z tym adresem e-mail już istnieje w systemie. Przejdź do logowania."
            )
        return email

    def validate_password(self, value: str) -> str:
        return validate_password_strength(value)

    def validate_telefon(self, value: str) -> str:
        digits = re.sub(r"\D", "", value or "")
        if len(digits) < 9:
            raise serializers.ValidationError(
                "Podaj poprawny numer telefonu (min. 9 cyfr)."
            )
        return value.strip()

    @transaction.atomic
    def create(self, validated_data):
        email = validated_data["email"]
        user = User.objects.create_user(
            login=generate_login(email),
            email=email,
            password=validated_data["password"],
            first_name=validated_data["imie"].strip(),
            last_name=validated_data["nazwisko"].strip(),
        )
        user.assign_role(Role.KLIENT)
        Client.objects.create(
            user=user,
            first_name=user.first_name,
            last_name=user.last_name,
            email=user.email,
            phone=validated_data["telefon"],
            address=validated_data["adres"],
            invoice_details=validated_data.get("daneFaktury", ""),
        )
        return user


class StaffSerializer(serializers.ModelSerializer):
    """Konto pracownika (Recepcjonista / Manager) - panel Managera."""

    imie = serializers.CharField(source="first_name", max_length=100)
    nazwisko = serializers.CharField(source="last_name", max_length=100)
    rola = serializers.ChoiceField(
        choices=[Role.RECEPCJONISTA, Role.MANAGER], write_only=True
    )
    czyAktywny = serializers.BooleanField(source="is_active", required=False)
    password = serializers.CharField(
        write_only=True, required=False, allow_blank=True, max_length=128
    )

    class Meta:
        model = User
        fields = [
            "id",
            "login",
            "email",
            "imie",
            "nazwisko",
            "rola",
            "czyAktywny",
            "password",
        ]
        read_only_fields = ["id"]

    def to_representation(self, instance):
        return {
            "id": instance.id,
            "login": instance.login,
            "email": instance.email,
            "imie": instance.first_name,
            "nazwisko": instance.last_name,
            "rola": instance.primary_role,
            "czyAktywny": instance.is_active,
        }

    def validate_email(self, value: str) -> str:
        email = value.strip().lower()
        queryset = User.objects.filter(email__iexact=email)
        if self.instance:
            queryset = queryset.exclude(pk=self.instance.pk)
        if queryset.exists():
            raise serializers.ValidationError("Ten adres e-mail jest już używany.")
        return email

    def validate_login(self, value: str) -> str:
        login = value.strip()
        queryset = User.objects.filter(login__iexact=login)
        if self.instance:
            queryset = queryset.exclude(pk=self.instance.pk)
        if queryset.exists():
            raise serializers.ValidationError("Ten login jest już używany.")
        return login

    def validate_password(self, value: str) -> str:
        if not value:
            return value
        return validate_password_strength(value)

    @transaction.atomic
    def create(self, validated_data):
        role_name = validated_data.pop("rola")
        explicit_password = validated_data.pop("password", "")
        password = explicit_password or self._temporary_password()
        user = User.objects.create_user(
            login=validated_data["login"],
            email=validated_data["email"],
            password=password,
            first_name=validated_data["first_name"].strip(),
            last_name=validated_data["last_name"].strip(),
            is_staff=(role_name == Role.MANAGER),
            is_superuser=(role_name == Role.MANAGER),
        )
        user.assign_role(role_name)
        # Hasło wygenerowane serwerowo przekazujemy jednorazowo w odpowiedzi,
        # aby Manager mógł je przekazać pracownikowi.
        self.generated_password = "" if explicit_password else password
        return user

    @transaction.atomic
    def update(self, instance, validated_data):
        role_name = validated_data.pop("rola", None)
        password = validated_data.pop("password", "")
        for attr in ("login", "email", "first_name", "last_name"):
            if attr in validated_data:
                setattr(instance, attr, validated_data[attr])
        if "is_active" in validated_data:
            instance.is_active = validated_data["is_active"]
        if password:
            instance.set_password(password)
        if role_name:
            instance.is_staff = role_name == Role.MANAGER or instance.is_superuser
            instance.is_superuser = role_name == Role.MANAGER
            UserRole.objects.filter(user=instance).exclude(role__name=role_name).delete()
            instance.assign_role(role_name)
        instance.save()
        return instance

    @staticmethod
    def _temporary_password() -> str:
        alphabet = string.ascii_letters + string.digits
        return "".join(secrets.choice(alphabet) for _ in range(14))
