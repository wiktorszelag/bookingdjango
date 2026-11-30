"""Powtarzalne dane demonstracyjne (role, konta, pokoje, rezerwacje, płatności).

Uruchomienie:
    python manage.py seed_demo

Polecenie jest idempotentne (nie tworzy duplikatów) i generuje ok. 400 rekordów
biznesowych: 8 pokoi, 3 kategorie, 40 klientów, 170+ rezerwacji i płatności.
"""

import random
from datetime import datetime, time, timedelta
from decimal import Decimal

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import Client, Role, User
from apps.hotel.models import Room, RoomCategory
from apps.payments.models import Payment
from apps.reservations.models import Reservation

CLIENT_PASSWORD = "Haslo123!"
RECEPTION_PASSWORD = "Recepcja123!"
MANAGER_PASSWORD = "Manager123!"

CATEGORIES = [
    ("Standard", "Komfortowy pokój z łazienką, Wi-Fi i strefą do pracy."),
    ("Deluxe", "Przestronny pokój z tarasem, minibarem i ekspresem do kawy."),
    ("Apartament VIP", "Apartament z salonem, sauną lub jacuzzi i widokiem na Tatry."),
]

ROOMS = [
    ("101", "Pokój 101 — Standard 2-os.", "Standard", 2, "240.00", ["Wi-Fi", "TV Smart", "Balkon"]),
    ("102", "Pokój 102 — Deluxe z Tarasem", "Deluxe", 2, "390.00", ["Wi-Fi", "Klimatyzacja", "Taras"]),
    ("103", "Pokój 103 — Rodzinny Standard", "Standard", 4, "340.00", ["Wi-Fi", "TV Smart", "Parking"]),
    ("201", "Apartament 201 — VIP z Jacuzzi", "Apartament VIP", 4, "750.00", ["Jacuzzi", "Salon", "Parking"]),
    ("202", "Pokój 202 — Rodzinny Deluxe", "Deluxe", 4, "480.00", ["Aneks kuchenny", "Klimatyzacja"]),
    ("301", "Apartament 301 — VIP z Sauną", "Apartament VIP", 3, "620.00", ["Sauna", "Kominek", "Taras"]),
    ("302", "Apartament 302 — Panoramiczny VIP", "Apartament VIP", 2, "890.00", ["Panorama Tatr", "Wanna"]),
    ("402", "Pokój 402 — Loft Deluxe", "Deluxe", 3, "360.00", ["Loft", "Ekspres do kawy"]),
]

FIRST_NAMES = ["Jan", "Anna", "Piotr", "Magdalena", "Tomasz", "Ewa", "Michał", "Katarzyna",
               "Paweł", "Agnieszka", "Marek", "Zofia", "Krzysztof", "Julia", "Adam", "Natalia"]
LAST_NAMES = ["Kowalski", "Nowak", "Wiśniewski", "Zielińska", "Lewandowski", "Dąbrowska",
              "Wójcik", "Kamińska", "Szymański", "Kaczmarek", "Piotrowski", "Grabowska"]
METHODS = [Payment.Method.BLIK, Payment.Method.CARD, Payment.Method.TRANSFER]


def payment_time(day, hour=12):
    return timezone.make_aware(datetime.combine(day, time(hour=hour)), timezone.get_current_timezone())


class Command(BaseCommand):
    help = "Tworzy dane demonstracyjne (ok. 400 rekordów, idempotentnie)."

    def add_arguments(self, parser):
        parser.add_argument("--force", action="store_true", help="Zezwól poza trybem DEBUG.")

    @transaction.atomic
    def handle(self, *args, **options):
        if not settings.DEBUG and not options["force"]:
            raise CommandError("Dane demo wymagają DEBUG=True lub flagi --force.")

        for name, description in (
            (Role.KLIENT, "Gość hotelowy"),
            (Role.RECEPCJONISTA, "Pracownik recepcji"),
            (Role.MANAGER, "Zarządca obiektu"),
        ):
            Role.objects.get_or_create(name=name, defaults={"description": description})

        manager = self._user("manager1", "manager@tatrzanskiwidok.pl", "Bartłomiej",
                             "Gruszczyński", MANAGER_PASSWORD, Role.MANAGER, True)
        reception = self._user("recepcja1", "recepcja@tatrzanskiwidok.pl", "Anna", "Nowak",
                               RECEPTION_PASSWORD, Role.RECEPCJONISTA)
        self._user("recepcja2", "tomasz.wisniewski@tatrzanskiwidok.pl", "Tomasz",
                   "Wiśniewski", RECEPTION_PASSWORD, Role.RECEPCJONISTA)

        categories = {
            name: RoomCategory.objects.get_or_create(name=name, defaults={"description": desc})[0]
            for name, desc in CATEGORIES
        }
        rooms = {}
        for number, name, category, capacity, price, amenities in ROOMS:
            room, _ = Room.objects.get_or_create(
                number=number,
                defaults={
                    "name": name,
                    "category": categories[category],
                    "capacity": capacity,
                    "price_per_night": Decimal(price),
                    "amenities": amenities,
                    "description": f"{name} w Hotelu Tatrzański Widok.",
                    "is_active": number != "402",
                },
            )
            rooms[number] = room

        main_user = self._user(
            "jan.kowalski", "jan.kowalski@example.com", "Jan", "Kowalski",
            CLIENT_PASSWORD, Role.KLIENT,
        )
        main_client = self._client("Jan", "Kowalski", "jan.kowalski@example.com",
                                   "+48 601 234 567", "ul. Marszałkowska 12/4, 00-001 Warszawa",
                                   "Kowalski IT Consulting, NIP: 5252525252", user=main_user)
        second_client = self._client("Magdalena", "Zielińska", "magda.zielinska@example.com",
                                     "+48 502 998 112", "ul. Floriańska 8, 31-021 Kraków")
        for index in range(2, 5):
            user = self._user(f"klient{index}", f"klient{index}@example.com",
                              FIRST_NAMES[index], LAST_NAMES[index], CLIENT_PASSWORD, Role.KLIENT)
            self._client(FIRST_NAMES[index], LAST_NAMES[index], user.email,
                         f"+48 600 100 20{index}", f"ul. Przykładowa {index}, 00-001 Warszawa",
                         user=user)

        guests = [main_client, second_client]
        for index in range(35):
            first = FIRST_NAMES[index % len(FIRST_NAMES)]
            last = LAST_NAMES[index % len(LAST_NAMES)]
            guests.append(
                self._client(first, last, f"gosc{index + 1:02d}@example.com",
                             f"+48 600 {200 + index:03d} {100 + index:03d}",
                             f"ul. Turystyczna {index + 1}, 34-500 Zakopane")
            )

        today = timezone.localdate()
        self._fixed_reservations(today, rooms, main_client, second_client, reception, manager)
        self._generated_reservations(today, rooms, guests, reception, manager)

        counts = {
            "role": Role.objects.count(),
            "users": User.objects.count(),
            "clients": Client.objects.count(),
            "categories": RoomCategory.objects.count(),
            "rooms": Room.objects.count(),
            "reservations": Reservation.objects.count(),
            "payments": Payment.objects.count(),
        }
        total = sum(counts.values())
        self.stdout.write(self.style.SUCCESS(f"Dane demonstracyjne gotowe (łącznie {total} rekordów)."))
        for key, value in counts.items():
            self.stdout.write(f"  {key}: {value}")
        self.stdout.write("Konta deweloperskie (tylko lokalnie):")
        self.stdout.write(f"  Klient:        jan.kowalski@example.com / {CLIENT_PASSWORD}")
        self.stdout.write(f"  Recepcjonista: recepcja@tatrzanskiwidok.pl / {RECEPTION_PASSWORD}")
        self.stdout.write(f"  Manager:       manager@tatrzanskiwidok.pl / {MANAGER_PASSWORD}")
        self.stdout.write(f"  Loginy: {manager.login}, {reception.login}")

    def _user(self, login, email, first, last, password, role, is_admin=False):
        user = User.objects.filter(login=login).first()
        if user is None:
            user = User.objects.create_user(
                login=login, email=email, password=password,
                first_name=first, last_name=last,
                is_staff=is_admin, is_superuser=is_admin,
            )
        user.assign_role(role)
        return user

    def _client(self, first, last, email, phone, address, invoice="", user=None):
        client, _ = Client.objects.get_or_create(
            email=email,
            defaults={
                "first_name": first, "last_name": last, "phone": phone,
                "address": address, "invoice_details": invoice, "user": user,
            },
        )
        return client

    def _reservation(self, *, code, client, room, check_in, check_out, status,
                     payment_status, method, users, paid_at=None, notes=""):
        if Reservation.objects.filter(code=code).exists():
            return
        nights = max(1, (check_out - check_in).days)
        reservation = Reservation.objects.create(
            code=code,
            client=client,
            room=room,
            check_in=check_in,
            check_out=check_out,
            guests=min(room.capacity, random.randint(1, room.capacity)),
            total_price=(Decimal(nights) * room.price_per_night).quantize(Decimal("0.01")),
            status=status,
            notes=notes,
            expires_at=(timezone.now() + timedelta(days=7)
                        if status == Reservation.Status.OCZEKUJE_NA_PLATNOSC else None),
            created_by=random.choice(users),
        )
        Payment.objects.create(
            transaction_id=f"PAY-SEED-{code[-6:]}",
            reservation=reservation,
            amount=reservation.total_price,
            currency=settings.PAYMENT_CURRENCY,
            method=method,
            status=payment_status,
            paid_at=paid_at,
            refunded_at=paid_at if payment_status == Payment.Status.REFUNDED else None,
            session_token=Payment.generate_session_token(),
        )

    def _fixed_reservations(self, today, rooms, client, second, reception, manager):
        year = today.year
        data = [
            ("9001", client, "101", -1, 0, Reservation.Status.ZAMELDOWANA,
             Payment.Status.COMPLETED, "BLIK", "Późny przyjazd po godz. 20:00"),
            ("9002", second, "102", 0, 3, Reservation.Status.POTWIERDZONA_OPLACONA,
             Payment.Status.COMPLETED, "Karta płatnicza", "Cichy pokój od strony ogrodu"),
            ("9003", client, "201", -4, -2, Reservation.Status.ZREALIZOWANA,
             Payment.Status.COMPLETED, "Szybki przelew", "Pobyt biznesowy"),
            ("9004", second, "301", 1, 4, Reservation.Status.OCZEKUJE_NA_PLATNOSC,
             Payment.Status.PENDING, "BLIK", "Przyjazd wieczorem"),
            ("9005", second, "202", 5, 7, Reservation.Status.ANULOWANA,
             Payment.Status.REFUNDED, "Karta płatnicza", "Anulacja przez klienta"),
            ("9006", client, "302", -10, -8, Reservation.Status.ZREALIZOWANA,
             Payment.Status.COMPLETED, "Karta płatnicza", ""),
        ]
        for suffix, who, room_no, start, end, status, pay_status, method, notes in data:
            check_in = today + timedelta(days=start)
            check_out = today + timedelta(days=end)
            paid_at = (
                payment_time(check_in - timedelta(days=2))
                if pay_status in (Payment.Status.COMPLETED, Payment.Status.REFUNDED)
                else None
            )
            self._reservation(
                code=f"BK-{year}-{suffix}", client=who, room=rooms[room_no],
                check_in=check_in, check_out=check_out, status=status,
                payment_status=pay_status, method=method, users=[reception, manager],
                paid_at=paid_at, notes=notes,
            )

    def _generated_reservations(self, today, rooms, guests, reception, manager):
        random.seed(2026)
        year = today.year
        index = 1000
        for room in rooms.values():
            if not room.is_active:
                continue
            past_cursor = today - timedelta(days=120)
            future_cursor = today + timedelta(days=3)
            for number in range(22):
                if number < 12:
                    start = past_cursor + timedelta(days=random.randint(1, 4))
                    past_cursor = start
                else:
                    start = future_cursor + timedelta(days=random.randint(1, 4))
                nights = random.randint(1, 4)
                end = start + timedelta(days=nights)
                # Przesuń termin, jeśli pokój jest już zajęty (spójność danych demo).
                while Reservation.objects.filter(
                    room=room, check_in__lt=end, check_out__gt=start
                ).exists():
                    start = end + timedelta(days=2)
                    end = start + timedelta(days=nights)
                if number < 12:
                    past_cursor = end
                else:
                    future_cursor = end

                if end <= today:
                    status, pay_status = (
                        (Reservation.Status.ZREALIZOWANA, Payment.Status.COMPLETED)
                        if random.random() < 0.85
                        else (Reservation.Status.ANULOWANA, Payment.Status.REFUNDED)
                    )
                elif start <= today < end:
                    status, pay_status = (
                        Reservation.Status.ZAMELDOWANA, Payment.Status.COMPLETED
                    )
                elif random.random() < 0.15:
                    status, pay_status = (
                        Reservation.Status.OCZEKUJE_NA_PLATNOSC, Payment.Status.PENDING
                    )
                else:
                    status, pay_status = (
                        Reservation.Status.POTWIERDZONA_OPLACONA, Payment.Status.COMPLETED
                    )

                method = random.choice(METHODS)
                paid_at = (
                    payment_time(start - timedelta(days=1))
                    if pay_status in (Payment.Status.COMPLETED, Payment.Status.REFUNDED)
                    else None
                )
                index += 1
                self._reservation(
                    code=f"BK-{year}-{index}",
                    client=random.choice(guests),
                    room=room,
                    check_in=start,
                    check_out=end,
                    status=status,
                    payment_status=pay_status,
                    method=method,
                    users=[reception, manager],
                    paid_at=paid_at,
                    notes="Rezerwacja demonstracyjna",
                )
