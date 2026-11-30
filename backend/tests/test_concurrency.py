"""Test współbieżności: dwa równoległe żądania nie mogą zarezerwować tego samego pokoju."""

import json
import threading
from datetime import timedelta
from decimal import Decimal

from django.db import connections
from django.test import TransactionTestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.reservations.models import Reservation

from .base import TEST_SETTINGS
from .factories import make_client, make_room


@TEST_SETTINGS
class ConcurrentReservationTests(TransactionTestCase):
    """Wymaga PostgreSQL - blokada wiersza ``SELECT ... FOR UPDATE``.

    Test nie jest uruchamiany na SQLite, ponieważ baza ta nie wspiera
    rzeczywistej współbieżności zapisów w wymaganym zakresie.
    """

    def setUp(self):
        self.room = make_room(price_per_night=Decimal("200.00"), capacity=2)
        self.today = timezone.localdate()
        self.check_in = self.today + timedelta(days=60)
        self.check_out = self.check_in + timedelta(days=3)

    def test_parallel_requests_create_exactly_one_reservation(self):
        barrier = threading.Barrier(2, timeout=15)
        statuses: list[int] = []
        errors: list[Exception] = []

        def book():
            try:
                client = APIClient()
                payload = {
                    "roomId": self.room.id,
                    "klient": {
                        "imie": "Gość",
                        "nazwisko": "Równoległy",
                        "email": "rownolegly@example.com",
                        "telefon": "+48 601 000 111",
                        "adres": "ul. Testowa 1",
                        "daneFaktury": "",
                    },
                    "dataZameldowania": self.check_in.isoformat(),
                    "dataWymeldowania": self.check_out.isoformat(),
                    "liczbaGosci": 2,
                    "metodaPlatnosci": "BLIK",
                }
                barrier.wait()
                response = client.post(
                    "/api/reservations/", json.dumps(payload), content_type="application/json"
                )
                statuses.append(response.status_code)
            except Exception as exc:  # noqa: BLE001 - raport błędu wątku
                errors.append(exc)
            finally:
                connections.close_all()

        threads = [threading.Thread(target=book) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=30)

        self.assertFalse(errors, f"Błędy w wątkach: {errors}")
        self.assertEqual(sorted(statuses), [201, 409], statuses)
        self.assertEqual(
            Reservation.objects.filter(
                room=self.room,
                check_in__lt=self.check_out,
                check_out__gt=self.check_in,
            )
            .exclude(status__in=["ANULOWANA", "ODRZUCONA"])
            .count(),
            1,
        )

    def test_parallel_walk_ins_create_exactly_one_reservation(self):
        """Walk-in z recepcji korzysta z tej samej blokady pokoju."""
        from apps.accounts.models import Role

        from .factories import make_user

        receptionist = make_user(Role.RECEPCJONISTA, login="konk_recepcja", email="konk@test.pl")
        barrier = threading.Barrier(2, timeout=15)
        statuses: list[int] = []

        def book():
            try:
                client = APIClient()
                client.force_authenticate(user=receptionist)
                payload = {
                    "roomId": self.room.id,
                    "klient": {
                        "imie": "Gość",
                        "nazwisko": "Zulicy",
                        "email": "walkin.konk@example.com",
                        "telefon": "+48 601 000 222",
                        "adres": "ul. Testowa 2",
                        "daneFaktury": "",
                    },
                    "dataZameldowania": self.today.isoformat(),
                    "dataWymeldowania": (self.today + timedelta(days=2)).isoformat(),
                    "liczbaGosci": 2,
                    "metodaPlatnosci": "Karta płatnicza",
                }
                barrier.wait()
                response = client.post(
                    "/api/reception/walk-in/", json.dumps(payload), content_type="application/json"
                )
                statuses.append(response.status_code)
            finally:
                connections.close_all()

        threads = [threading.Thread(target=book) for _ in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=30)

        self.assertEqual(sorted(statuses), [201, 409], statuses)
        self.assertEqual(
            Reservation.objects.filter(room=self.room, source="RECEPCJA").count(), 1
        )
