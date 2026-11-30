"""Testy struktury bazy danych: tabele biznesowe, widoki SQL i migracje."""

from datetime import timedelta

from django.db import connection
from django.db.migrations.recorder import MigrationRecorder
from django.test import TestCase
from django.utils import timezone

from apps.payments.models import Payment
from apps.reservations.models import Reservation
from apps.reservations.reception import fetch_daily_traffic_view

from .factories import make_reservation

BUSINESS_TABLES = [
    "roles",
    "users",
    "user_roles",
    "clients",
    "room_categories",
    "rooms",
    "reservations",
    "payments",
]


class DatabaseStructureTests(TestCase):
    def test_eight_business_tables_exist(self):
        tables = set(connection.introspection.table_names())
        for table in BUSINESS_TABLES:
            self.assertIn(table, tables, f"Brak tabeli {table}")

    def test_required_sql_views_exist(self):
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT viewname FROM pg_views WHERE schemaname = 'public'"
            )
            views = {row[0] for row in cursor.fetchall()}
        self.assertIn("v_dzisiejszy_ruch_gosci", views)
        self.assertIn("v_miesieczne_przychody_i_oblozenie", views)

    def test_erd_column_names(self):
        expected = {
            "users": {"username", "password_hash", "email", "first_name", "last_name", "is_active"},
            "clients": {"invoice_data"},
            "rooms": {"room_number", "capacity", "price_per_night"},
            "reservations": {"confirmation_number", "check_in_date", "check_out_date", "guest_count"},
            "payments": {"payment_method", "transaction_id", "amount", "status", "paid_at"},
        }
        with connection.cursor() as cursor:
            for table, columns in expected.items():
                cursor.execute(
                    "SELECT column_name FROM information_schema.columns WHERE table_name = %s",
                    [table],
                )
                found = {row[0] for row in cursor.fetchall()}
                self.assertTrue(columns.issubset(found), f"{table}: brak {columns - found}")

    def test_view_columns(self):
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT column_name FROM information_schema.columns "
                "WHERE table_name = 'v_dzisiejszy_ruch_gosci'"
            )
            daily_columns = {row[0] for row in cursor.fetchall()}
            cursor.execute(
                "SELECT column_name FROM information_schema.columns "
                "WHERE table_name = 'v_miesieczne_przychody_i_oblozenie'"
            )
            monthly_columns = {row[0] for row in cursor.fetchall()}
        for column in (
            "rezerwacja_id",
            "kod_rezerwacji",
            "gosc",
            "numer_pokoju",
            "status_rezerwacji",
            "status_platnosci",
            "kierunek",
        ):
            self.assertIn(column, daily_columns)
        for column in (
            "rok",
            "miesiac",
            "przychody",
            "zwroty",
            "przychod_netto",
            "liczba_platnosci",
            "zajete_doby",
            "dostepne_doby",
            "oblozenie_procent",
        ):
            self.assertIn(column, monthly_columns)

    def test_migrations_applied(self):
        applied = MigrationRecorder(connection).applied_migrations()
        self.assertIn(("reservations", "0002_sql_views"), applied)
        for app in ("accounts", "hotel", "reservations", "payments"):
            self.assertIn((app, "0001_initial"), applied)

    def test_daily_view_returns_today_movements(self):
        today = timezone.localdate()
        reservation = make_reservation(
            check_in=today,
            check_out=today + timedelta(days=2),
            status=Reservation.Status.POTWIERDZONA_OPLACONA,
        )
        rows = fetch_daily_traffic_view()
        matching = [row for row in rows if row["rezerwacja_id"] == reservation.id]
        self.assertEqual(len(matching), 1)
        self.assertEqual(matching[0]["kierunek"], "PRZYJAZD")
        self.assertEqual(matching[0]["status_platnosci"], "COMPLETED")

    def test_monthly_view_aggregates_payments(self):
        today = timezone.localdate()
        make_reservation(
            check_in=today + timedelta(days=1),
            check_out=today + timedelta(days=3),
            total_price="500.00",
            payment_status=Payment.Status.COMPLETED,
        )
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT przychody, zwroty, przychod_netto FROM "
                "v_miesieczne_przychody_i_oblozenie WHERE rok = %s AND miesiac = %s",
                [today.year, today.month],
            )
            row = cursor.fetchone()
        self.assertIsNotNone(row)
        self.assertGreaterEqual(float(row[0]), 500.0)
        self.assertGreaterEqual(float(row[2]), 0.0)

    def test_view_does_not_duplicate_amounts(self):
        """Widok nie dubluje płatności przy wielu próbach tej samej rezerwacji."""
        today = timezone.localdate()
        reservation = make_reservation(
            check_in=today + timedelta(days=1),
            check_out=today + timedelta(days=2),
            total_price="100.00",
            payment_status=Payment.Status.COMPLETED,
        )
        Payment.objects.create(
            transaction_id="PAY-TEST-FAILED-1",
            reservation=reservation,
            amount="100.00",
            currency="PLN",
            method="BLIK",
            status=Payment.Status.FAILED,
        )
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT przychody FROM v_miesieczne_przychody_i_oblozenie "
                "WHERE rok = %s AND miesiac = %s",
                [today.year, today.month],
            )
            row = cursor.fetchone()
        self.assertEqual(float(row[0]), 100.0)
