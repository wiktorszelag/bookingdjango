"""Testy panelu recepcji: dzienny ruch gości, walk-in i karta meldunkowa."""

from datetime import timedelta

from django.utils import timezone

from apps.payments.models import Payment
from apps.reservations.models import Reservation

from .base import BaseAPITestCase
from .factories import make_client, make_reservation, make_room


class DailyTrafficTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        today = timezone.localdate()
        self.arrival = make_reservation(
            check_in=today,
            check_out=today + timedelta(days=2),
            status=Reservation.Status.POTWIERDZONA_OPLACONA,
        )
        self.departure = make_reservation(
            check_in=today - timedelta(days=2),
            check_out=today,
            status=Reservation.Status.ZAMELDOWANA,
        )
        self.future = make_reservation(
            check_in=today + timedelta(days=5),
            check_out=today + timedelta(days=7),
        )
        self.cancelled = make_reservation(
            check_in=today,
            check_out=today + timedelta(days=1),
            status=Reservation.Status.ANULOWANA,
            payment_status=Payment.Status.REFUNDED,
        )

    def test_reception_daily_traffic_uses_sql_view_for_today(self):
        self.authenticate(self.receptionist)
        response = self.client.get("/api/reception/daily-traffic/")
        self.assertEqual(response.status_code, 200, response.content)
        data = response.json()
        self.assertEqual(data["date"], timezone.localdate().isoformat())
        self.assertEqual(data["source"], "v_dzisiejszy_ruch_gosci")
        arrival_ids = [item["id"] for item in data["check_ins"]]
        departure_ids = [item["id"] for item in data["check_outs"]]
        self.assertIn(self.arrival.id, arrival_ids)
        self.assertIn(self.departure.id, departure_ids)
        self.assertNotIn(self.cancelled.id, arrival_ids)
        self.assertTrue(data["ruchu"])
        row = next(item for item in data["ruchu"] if item["rezerwacja_id"] == self.arrival.id)
        self.assertEqual(row["kierunek"], "PRZYJAZD")
        self.assertEqual(row["status_rezerwacji"], "POTWIERDZONA_OPLACONA")
        self.assertEqual(row["status_platnosci"], "COMPLETED")
        self.assertIn("gosc", row)
        self.assertIn("numer_pokoju", row)

    def test_daily_traffic_for_other_date_uses_orm(self):
        self.authenticate(self.receptionist)
        day = self.future.check_in.isoformat()
        response = self.client.get(f"/api/reception/daily-traffic/?date={day}")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["source"], "reservations")
        self.assertEqual(data["counts"]["check_ins"], 1)
        self.assertEqual(data["check_ins"][0]["id"], self.future.id)

    def test_anonymous_cannot_read_daily_traffic(self):
        self.assertEqual(self.client.get("/api/reception/daily-traffic/").status_code, 401)

    def test_client_cannot_read_daily_traffic(self):
        self.authenticate(self.client_user)
        self.assertEqual(self.client.get("/api/reception/daily-traffic/").status_code, 403)

    def test_manager_can_read_manager_daily_report(self):
        self.authenticate(self.manager)
        response = self.client.get("/api/reports/daily-traffic/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("check_ins", response.json())


class WalkInTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.room = make_room(capacity=3)
        self.today = timezone.localdate()

    def walk_in_payload(self, **overrides):
        payload = {
            "roomId": self.room.id,
            "klient": {
                "imie": "Gość",
                "nazwisko": "Zulicy",
                "email": "walkin@example.com",
                "telefon": "+48 601 999 888",
                "adres": "ul. Nieznana 1",
                "daneFaktury": "",
            },
            "dataZameldowania": self.today.isoformat(),
            "dataWymeldowania": (self.today + timedelta(days=2)).isoformat(),
            "liczbaGosci": 2,
            "metodaPlatnosci": "Karta płatnicza",
            "uwagi": "Rezerwacja bezpośrednia",
        }
        payload.update(overrides)
        return payload

    def test_reception_creates_paid_walk_in(self):
        self.authenticate(self.receptionist)
        response = self.client.post(
            "/api/reception/walk-in/", self.walk_in_payload(), format="json"
        )
        self.assertEqual(response.status_code, 201, response.content)
        data = response.json()
        self.assertEqual(data["status"], "ZAMELDOWANA")
        self.assertEqual(data["platnosc"]["status"], "COMPLETED")
        self.assertIsNotNone(data["platnosc"]["dataKsiegowania"])
        self.assertEqual(data["zrodlo"], "RECEPCJA")
        reservation = Reservation.objects.get(pk=data["id"])
        self.assertEqual(reservation.source, "RECEPCJA")
        self.assertIsNotNone(reservation.checked_in_at)
        self.assertEqual(
            reservation.payments.first().status, Payment.Status.COMPLETED
        )

    def test_walk_in_with_future_date_rejected(self):
        self.authenticate(self.receptionist)
        payload = self.walk_in_payload(
            dataZameldowania=(self.today + timedelta(days=1)).isoformat(),
            dataWymeldowania=(self.today + timedelta(days=3)).isoformat(),
        )
        response = self.client.post("/api/reception/walk-in/", payload, format="json")
        self.assertEqual(response.status_code, 400)

    def test_client_cannot_create_walk_in(self):
        self.authenticate(self.client_user)
        response = self.client.post(
            "/api/reception/walk-in/", self.walk_in_payload(), format="json"
        )
        self.assertEqual(response.status_code, 403)

    def test_walk_in_overbooking_prevented(self):
        self.authenticate(self.receptionist)
        first = self.client.post(
            "/api/reception/walk-in/", self.walk_in_payload(), format="json"
        )
        self.assertEqual(first.status_code, 201)
        second = self.client.post(
            "/api/reception/walk-in/",
            self.walk_in_payload(
                klient={
                    "imie": "Inny",
                    "nazwisko": "Gość",
                    "email": "inny.walkin@example.com",
                    "telefon": "+48 601 123 123",
                    "adres": "ul. Inna 2",
                    "daneFaktury": "",
                }
            ),
            format="json",
        )
        self.assertEqual(second.status_code, 409)


class RegistrationCardTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.reservation = make_reservation(client=self.client_profile)

    def test_reception_can_download_registration_card(self):
        self.authenticate(self.receptionist)
        response = self.client.get(
            f"/api/reception/reservations/{self.reservation.id}/meldunek/"
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/pdf")
        self.assertTrue(response.content.startswith(b"%PDF"))
        self.assertGreater(len(response.content), 1000)

    def test_client_cannot_download_registration_card(self):
        self.authenticate(self.client_user)
        response = self.client.get(
            f"/api/reception/reservations/{self.reservation.id}/meldunek/"
        )
        self.assertEqual(response.status_code, 403)

    def test_anonymous_cannot_download_registration_card(self):
        response = self.client.get(
            f"/api/reception/reservations/{self.reservation.id}/meldunek/"
        )
        self.assertEqual(response.status_code, 401)
