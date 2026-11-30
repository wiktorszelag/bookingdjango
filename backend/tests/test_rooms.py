"""Testy katalogu pokoi, filtrowania i walidacji parametrów."""

from datetime import timedelta
from decimal import Decimal

from django.utils import timezone

from apps.hotel.models import Room, RoomCategory

from .base import BaseAPITestCase
from .factories import make_category, make_reservation, make_room


class RoomListTests(BaseAPITestCase):
    def setUp(self):
        super().setUp()
        self.standard = make_category("Standard")
        self.deluxe = make_category("Deluxe")
        self.room_small = make_room(
            self.standard, number="101", name="Pokój 101", capacity=2, price_per_night=Decimal("240.00")
        )
        self.room_family = make_room(
            self.standard, number="103", name="Pokój 103", capacity=4, price_per_night=Decimal("340.00")
        )
        self.room_deluxe = make_room(
            self.deluxe, number="102", name="Pokój 102", capacity=2, price_per_night=Decimal("390.00")
        )
        self.room_inactive = make_room(
            self.standard, number="402", name="Pokój 402", is_active=False
        )

    def test_public_catalog_returns_active_rooms_with_frontend_shape(self):
        response = self.client.get("/api/rooms/")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        numbers = {room["numerPokoju"] for room in data}
        self.assertNotIn("402", numbers)
        room = next(item for item in data if item["numerPokoju"] == "101")
        self.assertEqual(room["nazwa"], "Pokój 101")
        self.assertEqual(room["kategoria"], "Standard")
        self.assertIsInstance(room["cenaZaDobe"], int)
        self.assertIsInstance(room["categoryId"], int)
        self.assertIsInstance(room["czyAktywny"], bool)
        self.assertIsInstance(room["udogodnienia"], list)
        self.assertIsNone(room["dostepny"])

    def test_inactive_rooms_visible_only_to_staff(self):
        self.authenticate(self.receptionist)
        response = self.client.get("/api/rooms/?include_inactive=true")
        numbers = {room["numerPokoju"] for room in response.json()}
        self.assertIn("402", numbers)

    def test_guest_filter(self):
        response = self.client.get("/api/rooms/?guests=4")
        numbers = {room["numerPokoju"] for room in response.json()}
        self.assertEqual(numbers, {"103"})

    def test_category_filter_by_id(self):
        response = self.client.get(f"/api/rooms/?category={self.deluxe.id}")
        numbers = {room["numerPokoju"] for room in response.json()}
        self.assertEqual(numbers, {"102"})

    def test_category_filter_by_name(self):
        response = self.client.get("/api/rooms/?category=Standard")
        numbers = {room["numerPokoju"] for room in response.json()}
        self.assertEqual(numbers, {"101", "103"})

    def test_date_search_excludes_unavailable_rooms(self):
        today = timezone.localdate()
        make_reservation(
            room=self.room_small,
            check_in=today + timedelta(days=5),
            check_out=today + timedelta(days=7),
        )
        response = self.client.get(
            f"/api/rooms/?check_in={today + timedelta(days=5)}&check_out={today + timedelta(days=6)}"
        )
        self.assertEqual(response.status_code, 200)
        numbers = {room["numerPokoju"] for room in response.json()}
        self.assertNotIn("101", numbers)
        self.assertIn("103", numbers)

    def test_include_unavailable_returns_room_with_flag(self):
        today = timezone.localdate()
        make_reservation(
            room=self.room_small,
            check_in=today + timedelta(days=5),
            check_out=today + timedelta(days=7),
        )
        response = self.client.get(
            f"/api/rooms/?check_in={today + timedelta(days=5)}&check_out={today + timedelta(days=6)}"
            "&include_unavailable=true"
        )
        rooms = {room["numerPokoju"]: room for room in response.json()}
        self.assertFalse(rooms["101"]["dostepny"])
        self.assertTrue(rooms["103"]["dostepny"])

    def test_same_day_checkout_releases_room(self):
        today = timezone.localdate()
        make_reservation(
            room=self.room_small,
            check_in=today + timedelta(days=1),
            check_out=today + timedelta(days=3),
        )
        response = self.client.get(
            f"/api/rooms/?check_in={today + timedelta(days=3)}&check_out={today + timedelta(days=4)}"
        )
        numbers = {room["numerPokoju"] for room in response.json()}
        self.assertIn("101", numbers)

    def test_cancelled_reservation_does_not_block_room(self):
        today = timezone.localdate()
        make_reservation(
            room=self.room_small,
            check_in=today + timedelta(days=5),
            check_out=today + timedelta(days=7),
            status="ANULOWANA",
            payment_status="REFUNDED",
        )
        response = self.client.get(
            f"/api/rooms/?check_in={today + timedelta(days=5)}&check_out={today + timedelta(days=6)}"
        )
        numbers = {room["numerPokoju"] for room in response.json()}
        self.assertIn("101", numbers)

    def test_invalid_date_range_rejected(self):
        today = timezone.localdate()
        response = self.client.get(
            f"/api/rooms/?check_in={today + timedelta(days=3)}&check_out={today + timedelta(days=2)}"
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("detail", response.json())

    def test_missing_checkout_rejected(self):
        response = self.client.get(f"/api/rooms/?check_in={timezone.localdate()}")
        self.assertEqual(response.status_code, 400)

    def test_negative_guests_rejected(self):
        response = self.client.get("/api/rooms/?guests=-2")
        self.assertEqual(response.status_code, 400)


class RoomManagementTests(BaseAPITestCase):
    def test_create_room_returns_id_and_derived_category_name(self):
        self.authenticate(self.manager)
        category = make_category("Apartament VIP")
        response = self.client.post(
            "/api/rooms/",
            {
                "numerPokoju": "501",
                "nazwa": "Apartament 501",
                "categoryId": category.id,
                "pojemnosc": 4,
                "cenaZaDobe": "550.50",
                "udogodnienia": ["Sauna", "Taras"],
                "czyAktywny": True,
                "zdjecie": "https://example.com/room.jpg",
                "opis": "Nowy apartament",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.content)
        data = response.json()
        self.assertIsInstance(data["id"], int)
        self.assertEqual(data["kategoria"], "Apartament VIP")
        self.assertEqual(data["cenaZaDobe"], 550.5)
        room = Room.objects.get(pk=data["id"])
        self.assertEqual(room.amenities, ["Sauna", "Taras"])
        self.assertEqual(room.category, category)

    def test_delete_room_with_history_forbidden(self):
        self.authenticate(self.manager)
        room = make_room()
        make_reservation(room=room)
        response = self.client.delete(f"/api/rooms/{room.id}/")
        self.assertEqual(response.status_code, 400)
        self.assertTrue(Room.objects.filter(pk=room.id).exists())

    def test_delete_unused_room(self):
        self.authenticate(self.manager)
        room = make_room()
        response = self.client.delete(f"/api/rooms/{room.id}/")
        self.assertEqual(response.status_code, 204)
        self.assertFalse(Room.objects.filter(pk=room.id).exists())

    def test_category_crud(self):
        self.authenticate(self.manager)
        response = self.client.post(
            "/api/room-categories/",
            {"name": "Nowa kategoria", "description": "Opis"},
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        category = RoomCategory.objects.get(name="Nowa kategoria")
        room = make_room(category)
        self.assertEqual(self.client.delete(f"/api/room-categories/{category.id}/").status_code, 400)
        room.delete()
        self.assertEqual(self.client.delete(f"/api/room-categories/{category.id}/").status_code, 204)
