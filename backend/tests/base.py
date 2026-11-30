"""Wspólna klasa bazowa testów API."""

from django.test import override_settings
from rest_framework.test import APITestCase

from apps.accounts.models import Role

from .factories import ensure_roles, make_client, make_user

TEST_SETTINGS = override_settings(
    PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"],
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    PAYMENT_SIMULATOR_ENABLED=True,
    DEBUG=False,
)


@TEST_SETTINGS
class BaseAPITestCase(APITestCase):
    """Baza testów: role, konta trzech typów i pomocnicze logowanie."""

    def setUp(self):
        self.roles = ensure_roles()
        self.manager = make_user(Role.MANAGER, login="manager_test", email="manager@test.pl")
        self.receptionist = make_user(
            Role.RECEPCJONISTA, login="recepcja_test", email="recepcja@test.pl"
        )
        self.client_user = make_user(
            Role.KLIENT, login="klient_test", email="klient@test.pl"
        )
        self.client_profile = make_client(self.client_user)

    def login(self, identifier: str, password: str = "Testowe123!"):
        return self.client.post(
            "/api/auth/token/",
            {"email": identifier, "password": password},
            format="json",
        )

    def authenticate(self, user):
        self.client.force_authenticate(user=user)
