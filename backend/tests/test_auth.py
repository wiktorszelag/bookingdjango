"""Testy uwierzytelniania JWT, rejestracji i uprawnień opartych na rolach."""

from apps.accounts.models import Role, User

from .base import BaseAPITestCase
from .factories import make_client, make_reservation, make_room, make_user


class RegistrationTests(BaseAPITestCase):
    def test_public_registration_creates_client_account(self):
        payload = {
            "imie": "Zofia",
            "nazwisko": "Nowak",
            "email": "zofia.nowak@example.com",
            "telefon": "+48 601 555 444",
            "adres": "ul. Górna 5, 34-500 Zakopane",
            "daneFaktury": "",
            "password": "BardzoTajne123!",
        }
        response = self.client.post("/api/auth/register/", payload, format="json")
        self.assertEqual(response.status_code, 201, response.content)
        data = response.json()
        self.assertIn("access", data)
        self.assertIn("refresh", data)
        self.assertEqual(data["user"]["rola"], "Klient")
        user = User.objects.get(email="zofia.nowak@example.com")
        self.assertTrue(user.check_password("BardzoTajne123!"))
        self.assertNotEqual(user.password, "BardzoTajne123!")
        self.assertTrue(user.is_client)
        self.assertTrue(hasattr(user, "client_profile"))

    def test_registration_cannot_escalate_role(self):
        response = self.client.post(
            "/api/auth/register/",
            {
                "imie": "Marek",
                "nazwisko": "Podstępny",
                "email": "marek@example.com",
                "telefon": "+48 601 111 222",
                "adres": "ul. Testowa 2",
                "password": "BardzoTajne123!",
                "rola": "Manager",
                "role": "Manager",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.content)
        user = User.objects.get(email="marek@example.com")
        self.assertEqual(user.primary_role, Role.KLIENT)
        self.assertFalse(user.is_manager)

    def test_duplicate_email_rejected(self):
        self.client.post(
            "/api/auth/register/",
            {
                "imie": "Ala",
                "nazwisko": "Test",
                "email": "duplikat@example.com",
                "telefon": "+48 601 111 222",
                "adres": "ul. Testowa 2",
                "password": "BardzoTajne123!",
            },
            format="json",
        )
        response = self.client.post(
            "/api/auth/register/",
            {
                "imie": "Ala",
                "nazwisko": "Test",
                "email": "duplikat@example.com",
                "telefon": "+48 601 111 222",
                "adres": "ul. Testowa 2",
                "password": "BardzoTajne123!",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("detail", response.json())

    def test_weak_password_rejected(self):
        response = self.client.post(
            "/api/auth/register/",
            {
                "imie": "Ala",
                "nazwisko": "Test",
                "email": "slabe@example.com",
                "telefon": "+48 601 111 222",
                "adres": "ul. Testowa 2",
                "password": "12345678",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 400)


class AuthenticationTests(BaseAPITestCase):
    def test_login_with_email_and_login(self):
        by_email = self.login("klient@test.pl")
        self.assertEqual(by_email.status_code, 200, by_email.content)
        self.assertEqual(by_email.json()["user"]["rola"], "Klient")
        self.client.force_authenticate(user=None)
        by_login = self.client.post(
            "/api/auth/token/",
            {"login": "klient_test", "password": "Testowe123!"},
            format="json",
        )
        self.assertEqual(by_login.status_code, 200, by_login.content)

    def test_login_with_wrong_password(self):
        response = self.login("klient@test.pl", "ZleHaslo123!")
        self.assertEqual(response.status_code, 401)

    def test_blocked_staff_cannot_log_in(self):
        self.receptionist.is_active = False
        self.receptionist.save(update_fields=["is_active"])
        response = self.login("recepcja@test.pl")
        self.assertEqual(response.status_code, 403)
        self.assertIn("zablokowane", response.json()["detail"])

    def test_refresh_token_returns_new_access(self):
        tokens = self.login("klient@test.pl").json()
        self.client.force_authenticate(user=None)
        response = self.client.post(
            "/api/auth/token/refresh/", {"refresh": tokens["refresh"]}, format="json"
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("access", response.json())

    def test_jwt_authorizes_protected_endpoint(self):
        tokens = self.login("klient@test.pl").json()
        self.client.force_authenticate(user=None)
        response = self.client.get(
            "/api/reservations/my/",
            HTTP_AUTHORIZATION=f"Bearer {tokens['access']}",
        )
        self.assertEqual(response.status_code, 200)

    def test_me_endpoint(self):
        self.authenticate(self.client_user)
        response = self.client.get("/api/auth/me/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["email"], "klient@test.pl")


class RolePermissionTests(BaseAPITestCase):
    def test_client_cannot_list_staff(self):
        self.authenticate(self.client_user)
        self.assertEqual(self.client.get("/api/staff/").status_code, 403)

    def test_receptionist_cannot_list_staff(self):
        self.authenticate(self.receptionist)
        self.assertEqual(self.client.get("/api/staff/").status_code, 403)

    def test_manager_can_list_and_create_staff(self):
        self.authenticate(self.manager)
        self.assertEqual(self.client.get("/api/staff/").status_code, 200)
        response = self.client.post(
            "/api/staff/",
            {
                "login": "nowy_recepcjonista",
                "email": "nowy@test.pl",
                "imie": "Nowy",
                "nazwisko": "Pracownik",
                "rola": "Recepcjonista",
                "password": "RecepcjaNowa123!",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.json()["rola"], "Recepcjonista")
        self.assertTrue(
            User.objects.get(login="nowy_recepcjonista").is_receptionist
        )

    def test_client_cannot_create_room(self):
        self.authenticate(self.client_user)
        response = self.client.post(
            "/api/rooms/",
            {"numerPokoju": "999", "nazwa": "Pokój", "categoryId": 1, "pojemnosc": 2, "cenaZaDobe": 100},
            format="json",
        )
        self.assertEqual(response.status_code, 403)

    def test_receptionist_cannot_create_room(self):
        self.authenticate(self.receptionist)
        self.assertEqual(
            self.client.post("/api/rooms/", {}, format="json").status_code, 403
        )

    def test_manager_can_manage_rooms(self):
        self.authenticate(self.manager)
        response = self.client.post(
            "/api/rooms/",
            {
                "numerPokoju": "777",
                "nazwa": "Pokój Managerski",
                "categoryId": make_room().category_id,
                "pojemnosc": 3,
                "cenaZaDobe": 300,
                "udogodnienia": ["Wi-Fi"],
                "czyAktywny": True,
                "zdjecie": "",
                "opis": "Opis",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.content)
        self.assertIsInstance(response.json()["id"], int)

    def test_client_cannot_read_reports(self):
        self.authenticate(self.client_user)
        self.assertEqual(
            self.client.get("/api/reports/monthly-revenue/").status_code, 403
        )

    def test_receptionist_cannot_read_manager_reports(self):
        self.authenticate(self.receptionist)
        self.assertEqual(self.client.get("/api/reports/room-ranking/").status_code, 403)

    def test_receptionist_can_read_daily_traffic(self):
        self.authenticate(self.receptionist)
        self.assertEqual(self.client.get("/api/reception/daily-traffic/").status_code, 200)


class ObjectLevelAuthorizationTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        other_user = make_user(Role.KLIENT, login="inny_klient", email="inny@test.pl")
        other_client = make_client(other_user)
        self.other_reservation = make_reservation(client=other_client)
        self.own_reservation = make_reservation(client=self.client_profile)

    def test_client_cannot_read_other_reservation(self):
        self.authenticate(self.client_user)
        response = self.client.get(f"/api/reservations/{self.other_reservation.id}/")
        self.assertEqual(response.status_code, 403)

    def test_client_can_read_own_reservation(self):
        self.authenticate(self.client_user)
        response = self.client.get(f"/api/reservations/{self.own_reservation.id}/")
        self.assertEqual(response.status_code, 200)

    def test_client_cannot_cancel_other_reservation(self):
        self.authenticate(self.client_user)
        response = self.client.patch(
            f"/api/reservations/{self.other_reservation.id}/status/",
            {"status": "ANULOWANA"},
            format="json",
        )
        self.assertEqual(response.status_code, 403)

    def test_client_listing_contains_only_own_reservations(self):
        self.authenticate(self.client_user)
        response = self.client.get("/api/reservations/my/")
        self.assertEqual(response.status_code, 200)
        ids = [item["id"] for item in response.json()]
        self.assertIn(self.own_reservation.id, ids)
        self.assertNotIn(self.other_reservation.id, ids)

    def test_anonymous_cannot_list_reservations(self):
        response = self.client.get("/api/reservations/")
        self.assertEqual(response.status_code, 401)

    def test_staff_can_read_any_reservation(self):
        self.authenticate(self.receptionist)
        response = self.client.get(f"/api/reservations/{self.other_reservation.id}/")
        self.assertEqual(response.status_code, 200)
