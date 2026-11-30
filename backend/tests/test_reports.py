"""Testy raportów: przychody, obłożenie, ranking i anulowania."""

from datetime import timedelta
from decimal import Decimal

from django.utils import timezone

from apps.payments.models import Payment
from apps.reservations.models import Reservation

from .base import BaseAPITestCase
from .factories import make_category, make_reservation, make_room


class MonthlyRevenueTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.category = make_category("Standard")
        self.room = make_room(self.category, price_per_night=Decimal("100.00"))
        today = timezone.localdate()
        self.a = make_reservation(
            room=self.room,
            check_in=today + timedelta(days=20),
            check_out=today + timedelta(days=22),
            total_price=Decimal("200.00"),
            payment_status=Payment.Status.COMPLETED,
            method=Payment.Method.BLIK,
        )
        self.b = make_reservation(
            room=self.room,
            check_in=today + timedelta(days=25),
            check_out=today + timedelta(days=28),
            total_price=Decimal("300.00"),
            payment_status=Payment.Status.COMPLETED,
            method=Payment.Method.CARD,
        )
        self.c = make_reservation(
            room=self.room,
            check_in=today + timedelta(days=30),
            check_out=today + timedelta(days=32),
            total_price=Decimal("200.00"),
            payment_status=Payment.Status.REFUNDED,
            method=Payment.Method.CARD,
            status=Reservation.Status.ANULOWANA,
        )

    def test_monthly_revenue_calculations(self):
        self.authenticate(self.manager)
        month = timezone.localdate().strftime("%Y-%m")
        response = self.client.get(f"/api/reports/monthly-revenue/?month={month}")
        self.assertEqual(response.status_code, 200, response.content)
        data = response.json()
        self.assertEqual(data["gross_revenue"], 700)
        self.assertEqual(data["refunds"], 200)
        self.assertEqual(data["net_revenue"], 500)
        self.assertEqual(data["total_revenue"], 500)
        self.assertEqual(data["completed_count"], 3)
        by_method = {item["name"]: item["value"] for item in data["by_method"]}
        self.assertEqual(by_method["BLIK"], 200)
        self.assertEqual(by_method["Karta płatnicza"], 300)
        self.assertEqual(sum(by_method.values()), 500)
        by_category = {item["name"]: item["value"] for item in data["by_category"]}
        self.assertEqual(by_category["Standard"], 500)
        self.assertIsNotNone(data["occupancy"])
        self.assertEqual(data["occupancy"]["przychody"], 700)
        self.assertEqual(data["occupancy"]["zwroty"], 200)
        self.assertEqual(data["occupancy"]["przychod_netto"], 500)

    def test_invalid_month_rejected(self):
        self.authenticate(self.manager)
        self.assertEqual(
            self.client.get("/api/reports/monthly-revenue/?month=2026-13").status_code,
            400,
        )

    def test_client_cannot_read_monthly_report(self):
        self.authenticate(self.client_user)
        self.assertEqual(
            self.client.get("/api/reports/monthly-revenue/").status_code, 403
        )


class OccupancyTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.room_a = make_room(capacity=4)
        self.room_b = make_room(capacity=2)
        self.today = timezone.localdate()
        make_reservation(
            room=self.room_a,
            check_in=self.today,
            check_out=self.today + timedelta(days=2),
            guests=2,
            status=Reservation.Status.POTWIERDZONA_OPLACONA,
        )

    def test_occupancy_point_in_time_and_period(self):
        self.authenticate(self.manager)
        start = self.today
        end = self.today + timedelta(days=4)
        response = self.client.get(
            f"/api/reports/occupancy-rate/?date={self.today}&start_date={start}&end_date={end}"
        )
        self.assertEqual(response.status_code, 200, response.content)
        data = response.json()
        self.assertEqual(data["active_rooms_count"], 2)
        self.assertEqual(data["occupied_rooms_today"], 1)
        self.assertEqual(data["occupancy_rate"], 50)
        self.assertEqual(data["available_room_nights"], 8)
        self.assertEqual(data["occupied_room_nights"], 2)
        self.assertEqual(data["occupancy_rate_period"], 25.0)
        self.assertEqual(data["guest_nights_period"], 4)
        self.assertEqual(len(data["chart_data"]), 2)

    def test_partial_overlap_counts_only_intersection(self):
        self.authenticate(self.manager)
        make_reservation(
            room=self.room_b,
            check_in=self.today - timedelta(days=1),
            check_out=self.today + timedelta(days=1),
            status=Reservation.Status.POTWIERDZONA_OPLACONA,
        )
        start = self.today
        end = self.today + timedelta(days=1)
        response = self.client.get(
            f"/api/reports/occupancy-rate/?start_date={start}&end_date={end}"
        )
        data = response.json()
        self.assertEqual(data["occupied_room_nights"], 2)
        self.assertEqual(data["available_room_nights"], 2)
        self.assertEqual(data["occupancy_rate_period"], 100.0)

    def test_zero_rooms_handled(self):
        self.authenticate(self.manager)
        from apps.hotel.models import Room

        Room.objects.update(is_active=False)
        response = self.client.get("/api/reports/occupancy-rate/")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["active_rooms_count"], 0)
        self.assertEqual(data["occupancy_rate"], 0)
        self.assertEqual(data["occupancy_rate_period"], 0.0)

    def test_invalid_period_rejected(self):
        self.authenticate(self.manager)
        response = self.client.get(
            f"/api/reports/occupancy-rate/?start_date={self.today}&end_date={self.today - timedelta(days=1)}"
        )
        self.assertEqual(response.status_code, 400)


class RoomRankingTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.category = make_category("Deluxe")
        self.room_a = make_room(self.category, number="201", name="Pokój 201")
        self.room_b = make_room(self.category, number="202", name="Pokój 202")
        today = timezone.localdate()
        make_reservation(
            room=self.room_a,
            check_in=today + timedelta(days=10),
            check_out=today + timedelta(days=13),
            total_price=Decimal("300.00"),
        )
        make_reservation(
            room=self.room_a,
            check_in=today + timedelta(days=15),
            check_out=today + timedelta(days=17),
            total_price=Decimal("200.00"),
        )
        make_reservation(
            room=self.room_b,
            check_in=today + timedelta(days=20),
            check_out=today + timedelta(days=21),
            total_price=Decimal("100.00"),
        )
        make_reservation(
            room=self.room_b,
            check_in=today + timedelta(days=25),
            check_out=today + timedelta(days=30),
            status=Reservation.Status.ANULOWANA,
            payment_status=Payment.Status.REFUNDED,
            total_price=Decimal("500.00"),
        )

    def test_room_ranking_counts_and_average(self):
        self.authenticate(self.manager)
        response = self.client.get("/api/reports/room-ranking/")
        self.assertEqual(response.status_code, 200, response.content)
        data = response.json()
        by_number = {item["numerPokoju"]: item for item in data["rooms"]}
        self.assertEqual(by_number["201"]["reservationCount"], 2)
        self.assertEqual(by_number["201"]["totalNights"], 5)
        self.assertEqual(by_number["201"]["avgStay"], "2.5")
        self.assertEqual(by_number["201"]["totalEarnings"], 500)
        self.assertEqual(by_number["202"]["reservationCount"], 1)
        self.assertEqual(by_number["202"]["totalEarnings"], 100)
        self.assertEqual(data["rooms"][0]["numerPokoju"], "201")
        category = data["categories"][0]
        self.assertEqual(category["name"], "Deluxe")
        self.assertEqual(category["reservationCount"], 3)
        self.assertEqual(category["totalNights"], 6)


class CancellationsTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        today = timezone.localdate()
        self.cancelled = make_reservation(
            check_in=today + timedelta(days=10),
            check_out=today + timedelta(days=12),
            total_price=Decimal("200.00"),
            status=Reservation.Status.ANULOWANA,
            payment_status=Payment.Status.REFUNDED,
        )
        self.rejected = make_reservation(
            check_in=today + timedelta(days=14),
            check_out=today + timedelta(days=15),
            total_price=Decimal("300.00"),
            status=Reservation.Status.ODRZUCONA,
            payment_status=Payment.Status.FAILED,
        )
        self.failed_only = make_reservation(
            check_in=today + timedelta(days=16),
            check_out=today + timedelta(days=17),
            total_price=Decimal("100.00"),
            status=Reservation.Status.POTWIERDZONA_OPLACONA,
            payment_status=Payment.Status.FAILED,
        )

    def test_cancellations_report(self):
        self.authenticate(self.manager)
        response = self.client.get("/api/reports/cancellations/")
        self.assertEqual(response.status_code, 200, response.content)
        data = response.json()
        self.assertEqual(data["count"], 3)
        self.assertEqual(data["lost_revenue"], 600)
        self.assertEqual(data["refunded_amount"], 200)
        self.assertEqual(data["failed_transactions"], 2)
        self.assertEqual(len(data["rows"]), 3)
        self.assertEqual({row["status"] for row in data["rows"]}, {"ANULOWANA", "ODRZUCONA", "POTWIERDZONA_OPLACONA"})

    def test_receptionist_cannot_read_cancellations(self):
        self.authenticate(self.receptionist)
        self.assertEqual(self.client.get("/api/reports/cancellations/").status_code, 403)
