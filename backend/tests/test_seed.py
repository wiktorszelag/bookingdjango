"""Test polecenia generującego dane demonstracyjne."""

from django.core.management import call_command
from django.test import TestCase, override_settings

from apps.accounts.models import Client, Role, User
from apps.hotel.models import Room, RoomCategory
from apps.payments.models import Payment
from apps.reservations.models import Reservation


@override_settings(DEBUG=True)
class SeedDemoTests(TestCase):
    def test_seed_creates_over_200_records_and_is_idempotent(self):
        call_command("seed_demo", verbosity=0)
        first = {
            "roles": Role.objects.count(),
            "users": User.objects.count(),
            "clients": Client.objects.count(),
            "categories": RoomCategory.objects.count(),
            "rooms": Room.objects.count(),
            "reservations": Reservation.objects.count(),
            "payments": Payment.objects.count(),
        }
        self.assertGreaterEqual(sum(first.values()), 200)
        self.assertGreaterEqual(first["reservations"], 150)
        self.assertGreaterEqual(first["payments"], 150)
        self.assertGreaterEqual(first["clients"], 30)

        call_command("seed_demo", verbosity=0)
        second = {
            "roles": Role.objects.count(),
            "users": User.objects.count(),
            "clients": Client.objects.count(),
            "categories": RoomCategory.objects.count(),
            "rooms": Room.objects.count(),
            "reservations": Reservation.objects.count(),
            "payments": Payment.objects.count(),
        }
        self.assertEqual(first, second)
