"""Testy logiki rezerwacji: ceny, walidacja, statusy, anulowanie i wygasanie."""

from datetime import timedelta
from decimal import Decimal

from django.core.management import call_command
from django.test import override_settings
from django.utils import timezone

from apps.payments.models import Payment
from apps.reservations.models import Reservation

from .base import BaseAPITestCase
from .factories import make_client, make_reservation, make_room


def reservation_payload(room, check_in, check_out, **overrides):
    payload = {
        "roomId": room.id,
        "klient": {
            "imie": "Grażyna",
            "nazwisko": "Rezerwująca",
            "email": "grazyna@example.com",
            "telefon": "+48 601 222 333",
            "adres": "ul. Krupówki 1, 34-500 Zakopane",
            "daneFaktury": "",
        },
        "dataZameldowania": check_in.isoformat(),
        "dataWymeldowania": check_out.isoformat(),
        "liczbaGosci": 1,
        "metodaPlatnosci": "BLIK",
        "uwagi": "Test",
    }
    payload.update(overrides)
    return payload


class ReservationCreationTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.room = make_room(price_per_night=Decimal("250.00"), capacity=2)
        self.today = timezone.localdate()
        self.check_in = self.today + timedelta(days=30)
        self.check_out = self.today + timedelta(days=33)

    def test_create_reservation_returns_pending_state_and_server_price(self):
        payload = reservation_payload(
            self.room,
            self.check_in,
            self.check_out,
            kwotaCalkowita=1,
            platnosc={"status": "COMPLETED"},
            status="POTWIERDZONA_OPLACONA",
        )
        response = self.client.post("/api/reservations/", payload, format="json")
        self.assertEqual(response.status_code, 201, response.content)
        data = response.json()
        self.assertEqual(data["status"], "OCZEKUJE_NA_PLATNOSC")
        self.assertEqual(data["kwotaCalkowita"], 750)
        self.assertEqual(data["platnosc"]["status"], "PENDING")
        self.assertTrue(data["numerPotwierdzenia"].startswith("#BK-"))
        self.assertIn("idTransakcji", data["platnosc"])
        self.assertIn("payment_session", data)
        reservation = Reservation.objects.get(pk=data["id"])
        self.assertEqual(reservation.total_price, Decimal("750.00"))
        self.assertEqual(reservation.payments.count(), 1)
        self.assertIsNotNone(reservation.expires_at)

    def test_invalid_dates_rejected(self):
        payload = reservation_payload(self.room, self.check_out, self.check_in)
        response = self.client.post("/api/reservations/", payload, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("detail", response.json())

    def test_same_day_dates_rejected(self):
        payload = reservation_payload(self.room, self.check_in, self.check_in)
        response = self.client.post("/api/reservations/", payload, format="json")
        self.assertEqual(response.status_code, 400)

    def test_guest_capacity_exceeded_rejected(self):
        payload = reservation_payload(self.room, self.check_in, self.check_out, liczbaGosci=3)
        response = self.client.post("/api/reservations/", payload, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("detail", response.json())

    def test_zero_guests_rejected(self):
        payload = reservation_payload(self.room, self.check_in, self.check_out, liczbaGosci=0)
        self.assertEqual(
            self.client.post("/api/reservations/", payload, format="json").status_code, 400
        )

    def test_unknown_room_rejected(self):
        payload = reservation_payload(self.room, self.check_in, self.check_out)
        payload["roomId"] = 999999
        self.assertEqual(
            self.client.post("/api/reservations/", payload, format="json").status_code, 400
        )

    def test_inactive_room_rejected(self):
        inactive = make_room(is_active=False)
        payload = reservation_payload(inactive, self.check_in, self.check_out)
        self.assertEqual(
            self.client.post("/api/reservations/", payload, format="json").status_code, 400
        )

    def test_overlapping_reservation_rejected(self):
        first = self.client.post(
            "/api/reservations/",
            reservation_payload(self.room, self.check_in, self.check_out),
            format="json",
        )
        self.assertEqual(first.status_code, 201)
        second = self.client.post(
            "/api/reservations/",
            reservation_payload(self.room, self.check_in + timedelta(days=1), self.check_out),
            format="json",
        )
        self.assertEqual(second.status_code, 409)

    def test_same_day_checkout_and_checkin_allowed(self):
        first = self.client.post(
            "/api/reservations/",
            reservation_payload(self.room, self.check_in, self.check_out),
            format="json",
        )
        self.assertEqual(first.status_code, 201)
        second = self.client.post(
            "/api/reservations/",
            reservation_payload(
                self.room,
                self.check_out,
                self.check_out + timedelta(days=2),
            ),
            format="json",
        )
        self.assertEqual(second.status_code, 201, second.content)

    def test_cancelled_reservation_does_not_block(self):
        make_reservation(
            room=self.room,
            check_in=self.check_in,
            check_out=self.check_out,
            status=Reservation.Status.ANULOWANA,
            payment_status=Payment.Status.REFUNDED,
        )
        response = self.client.post(
            "/api/reservations/",
            reservation_payload(self.room, self.check_in, self.check_out),
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.content)

    def test_expired_pending_reservation_does_not_block(self):
        make_reservation(
            room=self.room,
            check_in=self.check_in,
            check_out=self.check_out,
            status=Reservation.Status.OCZEKUJE_NA_PLATNOSC,
            payment_status=Payment.Status.PENDING,
            expires_at=timezone.now() - timedelta(minutes=5),
        )
        response = self.client.post(
            "/api/reservations/",
            reservation_payload(self.room, self.check_in, self.check_out),
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.content)

    def test_authenticated_client_reservation_uses_profile(self):
        self.authenticate(self.client_user)
        response = self.client.post(
            "/api/reservations/",
            reservation_payload(self.room, self.check_in, self.check_out),
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        reservation = Reservation.objects.get(pk=response.json()["id"])
        self.assertEqual(reservation.client.user_id, self.client_user.id)


class ReservationQueryTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.own = make_reservation(client=self.client_profile)
        other_client = make_client()
        self.other = make_reservation(client=other_client)

    def test_client_sees_only_own_reservations(self):
        self.authenticate(self.client_user)
        response = self.client.get("/api/reservations/")
        self.assertEqual(response.status_code, 200)
        ids = [item["id"] for item in response.json()]
        self.assertEqual(ids, [self.own.id])

    def test_staff_sees_all_reservations(self):
        self.authenticate(self.receptionist)
        response = self.client.get("/api/reservations/")
        ids = {item["id"] for item in response.json()}
        self.assertTrue({self.own.id, self.other.id}.issubset(ids))

    def test_staff_can_filter_by_status_and_search(self):
        self.authenticate(self.receptionist)
        response = self.client.get("/api/reservations/?status=ANULOWANA")
        self.assertEqual(response.json(), [])
        response = self.client.get(f"/api/reservations/?q={self.own.code}")
        self.assertEqual(len(response.json()), 1)


class ReservationUpdateTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.room = make_room(price_per_night=Decimal("200.00"))
        self.other_room = make_room(price_per_night=Decimal("300.00"))
        self.reservation = make_reservation(
            room=self.room,
            check_in=timezone.localdate() + timedelta(days=20),
            check_out=timezone.localdate() + timedelta(days=22),
            status=Reservation.Status.OCZEKUJE_NA_PLATNOSC,
            payment_status=Payment.Status.PENDING,
        )

    def test_reception_can_change_room_and_price_is_recomputed(self):
        self.authenticate(self.receptionist)
        response = self.client.patch(
            f"/api/reservations/{self.reservation.id}/",
            {
                "roomId": self.other_room.id,
                "dataZameldowania": (timezone.localdate() + timedelta(days=21)).isoformat(),
                "dataWymeldowania": (timezone.localdate() + timedelta(days=24)).isoformat(),
                "liczbaGosci": 2,
                "uwagi": "Zmienione",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.content)
        data = response.json()
        self.assertEqual(data["roomId"], self.other_room.id)
        self.assertEqual(data["kwotaCalkowita"], 900)
        self.assertEqual(data["platnosc"]["kwota"], 900)
        self.assertEqual(data["liczbaGosci"], 2)

    def test_client_cannot_edit_reservation(self):
        self.authenticate(self.client_user)
        response = self.client.patch(
            f"/api/reservations/{self.reservation.id}/",
            {"uwagi": "Hakerska zmiana"},
            format="json",
        )
        self.assertEqual(response.status_code, 403)

    def test_overlapping_update_rejected(self):
        conflicting = make_reservation(
            room=self.other_room,
            check_in=timezone.localdate() + timedelta(days=25),
            check_out=timezone.localdate() + timedelta(days=27),
        )
        self.authenticate(self.receptionist)
        response = self.client.patch(
            f"/api/reservations/{self.reservation.id}/",
            {"roomId": self.other_room.id, "dataZameldowania": conflicting.check_in.isoformat(), "dataWymeldowania": conflicting.check_out.isoformat()},
            format="json",
        )
        self.assertEqual(response.status_code, 409)


class ReservationStatusTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.today = timezone.localdate()
        self.reservation = make_reservation(
            client=self.client_profile,
            check_in=self.today,
            check_out=self.today + timedelta(days=2),
            status=Reservation.Status.POTWIERDZONA_OPLACONA,
            payment_status=Payment.Status.COMPLETED,
        )

    def test_client_cannot_confirm_reservation(self):
        self.authenticate(self.client_user)
        response = self.client.patch(
            f"/api/reservations/{self.reservation.id}/status/",
            {"status": "POTWIERDZONA_OPLACONA"},
            format="json",
        )
        self.assertEqual(response.status_code, 403)

    def test_client_can_cancel_own_paid_reservation_and_gets_refund(self):
        self.authenticate(self.client_user)
        response = self.client.patch(
            f"/api/reservations/{self.reservation.id}/status/",
            {"status": "ANULOWANA"},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["status"], "ANULOWANA")
        self.assertEqual(response.json()["platnosc"]["status"], "REFUNDED")
        self.reservation.refresh_from_db()
        self.assertEqual(self.reservation.status, Reservation.Status.ANULOWANA)

    def test_reception_check_in_requires_confirmed_reservation(self):
        self.authenticate(self.receptionist)
        pending = make_reservation(
            check_in=self.today,
            check_out=self.today + timedelta(days=1),
            status=Reservation.Status.OCZEKUJE_NA_PLATNOSC,
            payment_status=Payment.Status.PENDING,
        )
        response = self.client.post(f"/api/reception/reservations/{pending.id}/check-in/")
        self.assertEqual(response.status_code, 409)

    def test_check_in_and_check_out_flow(self):
        self.authenticate(self.receptionist)
        response = self.client.post(f"/api/reception/reservations/{self.reservation.id}/check-in/")
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["status"], "ZAMELDOWANA")
        self.assertEqual(
            Reservation.objects.get(pk=self.reservation.id).status,
            Reservation.Status.ZAMELDOWANA,
        )
        response = self.client.post(f"/api/reception/reservations/{self.reservation.id}/check-out/")
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json()["status"], "ZREALIZOWANA")

    def test_check_out_requires_checked_in_state(self):
        self.authenticate(self.receptionist)
        response = self.client.post(f"/api/reception/reservations/{self.reservation.id}/check-out/")
        self.assertEqual(response.status_code, 409)

    def test_client_cannot_check_in(self):
        self.authenticate(self.client_user)
        response = self.client.post(f"/api/reception/reservations/{self.reservation.id}/check-in/")
        self.assertEqual(response.status_code, 403)

    def test_invalid_status_value_rejected(self):
        self.authenticate(self.manager)
        response = self.client.patch(
            f"/api/reservations/{self.reservation.id}/status/",
            {"status": "DOWOLNY_STATUS"},
            format="json",
        )
        self.assertEqual(response.status_code, 400)


class ExpirationTests(BaseAPITestCase):
    @override_settings(PAYMENT_EXPIRY_MINUTES=30)
    def test_expire_command_rejects_unpaid_reservation(self):
        room = make_room()
        reservation = make_reservation(
            room=room,
            check_in=timezone.localdate() + timedelta(days=5),
            check_out=timezone.localdate() + timedelta(days=7),
            status=Reservation.Status.OCZEKUJE_NA_PLATNOSC,
            payment_status=Payment.Status.PENDING,
            expires_at=timezone.now() - timedelta(minutes=1),
        )
        call_command("expire_unpaid_reservations", verbosity=0)
        reservation.refresh_from_db()
        self.assertEqual(reservation.status, Reservation.Status.ODRZUCONA)
        self.assertEqual(
            reservation.payments.first().status, Payment.Status.FAILED
        )
        self.assertFalse(reservation.is_blocking)

        # Pokój jest ponownie dostępny.
        response = self.client.get(
            f"/api/rooms/?check_in={reservation.check_in}&check_out={reservation.check_out}"
        )
        numbers = {item["numerPokoju"] for item in response.json()}
        self.assertIn(room.number, numbers)

    def test_pending_reservation_not_expired_still_blocks(self):
        room = make_room()
        make_reservation(
            room=room,
            check_in=timezone.localdate() + timedelta(days=5),
            check_out=timezone.localdate() + timedelta(days=7),
            status=Reservation.Status.OCZEKUJE_NA_PLATNOSC,
            payment_status=Payment.Status.PENDING,
            expires_at=timezone.now() + timedelta(minutes=10),
        )
        response = self.client.get(
            f"/api/rooms/?check_in={timezone.localdate() + timedelta(days=5)}"
            f"&check_out={timezone.localdate() + timedelta(days=6)}"
        )
        numbers = {item["numerPokoju"] for item in response.json()}
        self.assertNotIn(room.number, numbers)
