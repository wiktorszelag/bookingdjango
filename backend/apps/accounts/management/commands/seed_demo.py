"""Polecenie zarządzania: powtarzalne dane demonstracyjne.

Tworzy role, konta (klient, recepcja, manager), kategorie, pokoje, rezerwacje
i płatności na potrzeby prezentacji projektu. Polecenie jest idempotentne -
ponowne uruchomienie nie tworzy duplikatów. Nie nadpisuje istniejących danych
(o ile nie użyto --force).
"""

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

DEMO_PASSWORD_CLIENT = "Haslo123!"
DEMO_PASSWORD_RECEPTION = "Recepcja123!"
DEMO_PASSWORD_MANAGER = "Manager123!"

ROOM_SEED = [
    {
        "number": "101",
        "name": "Pokój 101 — Standard 2-os.",
        "category": "Standard",
        "capacity": 2,
        "price": Decimal("240.00"),
        "amenities": [
            "Wi-Fi 300 Mb/s",
            'TV Smart 50"',
            "Łazienka z prysznicem",
            "Balkon z widokiem na Giewont",
            "Zestaw powitalny (kawa/herbata)",
        ],
        "image_url": "https://images.unsplash.com/photo-1590490360182-c33d57733427?auto=format&fit=crop&w=1000&q=80",
        "description": "Przytulny, nowocześnie urządzony pokój dwuosobowy na I piętrze hotelu. "
        "Z balkonu roztacza się bezpośredni widok na pasmo Tatr.",
        "is_active": True,
    },
    {
        "number": "102",
        "name": "Pokój 102 — Deluxe z Tarasem",
        "category": "Deluxe",
        "capacity": 2,
        "price": Decimal("390.00"),
        "amenities": [
            "Wi-Fi 600 Mb/s",
            "Klimatyzacja",
            "Taras słoneczny",
            "Ekspres Nespresso",
            "Minibar",
            "Sejf cyfrowy",
        ],
        "image_url": "https://images.unsplash.com/photo-1582719478250-c89cae4dc85b?auto=format&fit=crop&w=1000&q=80",
        "description": "Jasny, przestronny pokój typu Deluxe z prywatnym tarasem wypoczynkowym, "
        "klimatyzacją oraz strefą relaksu.",
        "is_active": True,
    },
    {
        "number": "103",
        "name": "Pokój 103 — Rodzinny Standard",
        "category": "Standard",
        "capacity": 4,
        "price": Decimal("340.00"),
        "amenities": [
            "Wi-Fi",
            "TV Smart",
            "Łazienka z prysznicem",
            "Lodówka hotelowa",
            "Balkon",
            "Parking w cenie",
        ],
        "image_url": "https://images.unsplash.com/photo-1631049307264-da0ec9d70304?auto=format&fit=crop&w=1000&q=80",
        "description": "Wygodny pokój rodzinny z podwójnym łóżkiem małżeńskim oraz rozkładaną sofą "
        "dwuosobową, idealny na pobyt z dziećmi.",
        "is_active": True,
    },
    {
        "number": "201",
        "name": "Apartament 201 — VIP z Jacuzzi",
        "category": "Apartament VIP",
        "capacity": 4,
        "price": Decimal("750.00"),
        "amenities": [
            "Wi-Fi 1 Gb/s",
            "Klimatyzacja dwustrefowa",
            "Prywatne Jacuzzi",
            "Salon wypoczynkowy",
            "Chłodziarka do wina",
            "Room Service 24/7",
            "Parking podziemny",
        ],
        "image_url": "https://images.unsplash.com/photo-1578683010236-d716f9a3f461?auto=format&fit=crop&w=1000&q=80",
        "description": "Reprezentacyjny dwupokojowy apartament na II piętrze z prywatną strefą relaksu, "
        "wanną z hydromasażem oraz widokiem na góry.",
        "is_active": True,
    },
    {
        "number": "202",
        "name": "Pokój 202 — Rodzinny Deluxe",
        "category": "Deluxe",
        "capacity": 4,
        "price": Decimal("480.00"),
        "amenities": [
            "Wi-Fi",
            "Klimatyzacja",
            "Aneks kuchenny ze zmywarką",
            "Dwie sypialnie",
            'TV 55" Smart',
            "Parking w cenie",
        ],
        "image_url": "https://images.unsplash.com/photo-1566665797739-1674de7a421a?auto=format&fit=crop&w=1000&q=80",
        "description": "Funkcjonalny apartament rodzinny z oddzielną częścią dzienną oraz kompletnie "
        "wyposażonym aneksem kuchennym.",
        "is_active": True,
    },
    {
        "number": "301",
        "name": "Apartament 301 — VIP z Sauną",
        "category": "Apartament VIP",
        "capacity": 3,
        "price": Decimal("620.00"),
        "amenities": [
            "Prywatna sauna fińska",
            "Wi-Fi",
            "Kominek",
            "Taras widokowy",
            "Ekspres ciśnieniowy",
            "Klimatyzacja",
        ],
        "image_url": "https://images.unsplash.com/photo-1618773928121-c32242e63f39?auto=format&fit=crop&w=1000&q=80",
        "description": "Ekskluzywny apartament na III piętrze z własną sauną fińską oraz kominkiem, "
        "gwarantujący pełną regenerację po górskich wędrówkach.",
        "is_active": True,
    },
    {
        "number": "302",
        "name": "Apartament 302 — Panoramiczny VIP",
        "category": "Apartament VIP",
        "capacity": 2,
        "price": Decimal("890.00"),
        "amenities": [
            "Panorama Tatr",
            "Światłowód 1 Gb/s",
            "Gabinet do pracy",
            "Ekspres kolbowy",
            "Wanna wolnostojąca",
            "Obsługa Concierge",
        ],
        "image_url": "https://images.unsplash.com/photo-1502672260266-1c1ef2d93688?auto=format&fit=crop&w=1000&q=80",
        "description": "Prestiżowy apartament narożny z przeszklonym salonem i panoramicznym widokiem "
        "na Tatry. Idealny na pobyty biznesowe i wypoczynkowe.",
        "is_active": True,
    },
    {
        "number": "402",
        "name": "Pokój 402 — Loft Deluxe",
        "category": "Deluxe",
        "capacity": 3,
        "price": Decimal("360.00"),
        "amenities": [
            "Wi-Fi",
            "Klimatyzacja",
            "Wnętrze typu Loft",
            "Ekspres do kawy",
            "Miejsce postojowe",
        ],
        "image_url": "https://images.unsplash.com/photo-1591088398332-8a7791972843?auto=format&fit=crop&w=1000&q=80",
        "description": "Designerski pokój typu loft na poddaszu hotelu (wyłączony ze sprzedaży "
        "na czas planowej konserwacji).",
        "is_active": False,
    },
]

CATEGORY_SEED = [
    ("Standard", "Komfortowy pokój hotelowy z łazienką, szybkim Wi-Fi i strefą do pracy."),
    (
        "Deluxe",
        "Przestronny pokój o podwyższonym standardzie z tarasem, minibarem i ekspresem do kawy.",
    ),
    (
        "Apartament VIP",
        "Dwupokojowy, luksusowy apartament z salonem, prywatną sauną lub jacuzzi oraz panoramicznym widokiem.",
    ),
]


class Command(BaseCommand):
    help = "Tworzy powtarzalne dane demonstracyjne (konta, pokoje, rezerwacje, płatności)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--force",
            action="store_true",
            help="Zezwól na uruchomienie przy DJANGO_DEBUG=False (tylko środowisko testowe).",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        if not settings.DEBUG and not options["force"]:
            raise CommandError(
                "Dane demonstracyjne można tworzyć wyłącznie w trybie DEBUG. "
                "Użyj --force tylko w kontrolowanym środowisku testowym."
            )

        roles = {}
        for name, description in (
            (Role.KLIENT, "Gość hotelowy z kontem online"),
            (Role.RECEPCJONISTA, "Pracownik recepcji"),
            (Role.MANAGER, "Zarządca obiektu / administrator"),
        ):
            role, _ = Role.objects.get_or_create(name=name, defaults={"description": description})
            roles[name] = role

        manager = self._user(
            login="manager1",
            email="manager@tatrzanskiwidok.pl",
            first_name="Bartłomiej",
            last_name="Gruszczyński",
            password=DEMO_PASSWORD_MANAGER,
            role=Role.MANAGER,
            is_staff=True,
            is_superuser=True,
        )
        reception = self._user(
            login="recepcja1",
            email="recepcja@tatrzanskiwidok.pl",
            first_name="Anna",
            last_name="Nowak",
            password=DEMO_PASSWORD_RECEPTION,
            role=Role.RECEPCJONISTA,
        )
        self._user(
            login="recepcja2",
            email="tomasz.wisniewski@tatrzanskiwidok.pl",
            first_name="Tomasz",
            last_name="Wiśniewski",
            password=DEMO_PASSWORD_RECEPTION,
            role=Role.RECEPCJONISTA,
        )

        client_user = self._user(
            login="jan.kowalski",
            email="jan.kowalski@example.com",
            first_name="Jan",
            last_name="Kowalski",
            password=DEMO_PASSWORD_CLIENT,
            role=Role.KLIENT,
        )
        client, _ = Client.objects.get_or_create(
            user=client_user,
            defaults={
                "first_name": "Jan",
                "last_name": "Kowalski",
                "email": "jan.kowalski@example.com",
                "phone": "+48 601 234 567",
                "address": "ul. Marszałkowska 12/4, 00-001 Warszawa",
                "invoice_details": "Kowalski IT Consulting, NIP: 5252525252",
            },
        )

        categories = {}
        for name, description in CATEGORY_SEED:
            category, _ = RoomCategory.objects.get_or_create(
                name=name, defaults={"description": description}
            )
            categories[name] = category

        rooms = {}
        for data in ROOM_SEED:
            room, created = Room.objects.get_or_create(
                number=data["number"],
                defaults={
                    "name": data["name"],
                    "category": categories[data["category"]],
                    "capacity": data["capacity"],
                    "price_per_night": data["price"],
                    "amenities": data["amenities"],
                    "image_url": data["image_url"],
                    "description": data["description"],
                    "is_active": data["is_active"],
                },
            )
            rooms[data["number"]] = room

        second_client = Client.objects.filter(
            email="magda.zielinska@example.com", user__isnull=True
        ).first()
        if second_client is None:
            second_client = Client.objects.create(
                first_name="Magdalena",
                last_name="Zielińska",
                email="magda.zielinska@example.com",
                phone="+48 502 998 112",
                address="ul. Floriańska 8, 31-021 Kraków",
                invoice_details="",
            )

        today = timezone.localdate()
        year = today.year
        demo_reservations = [
            {
                "suffix": "900001",
                "room": rooms["101"],
                "client": client,
                "check_in": today - timedelta(days=1),
                "check_out": today,
                "guests": 2,
                "status": Reservation.Status.ZAMELDOWANA,
                "notes": "Późny przyjazd po godz. 20:00",
                "payment": ("COMPLETED", "BLIK", today - timedelta(days=2)),
            },
            {
                "suffix": "900002",
                "room": rooms["102"],
                "client": second_client,
                "check_in": today,
                "check_out": today + timedelta(days=3),
                "guests": 2,
                "status": Reservation.Status.POTWIERDZONA_OPLACONA,
                "notes": "Proszę o cichy pokój od strony ogrodu",
                "payment": ("COMPLETED", "Karta płatnicza", today - timedelta(days=1)),
            },
            {
                "suffix": "900003",
                "room": rooms["201"],
                "client": client,
                "check_in": today - timedelta(days=4),
                "check_out": today - timedelta(days=2),
                "guests": 2,
                "status": Reservation.Status.ZREALIZOWANA,
                "notes": "Pobyt biznesowy",
                "payment": ("COMPLETED", "Szybki przelew", today - timedelta(days=10)),
            },
            {
                "suffix": "900004",
                "room": rooms["301"],
                "client": second_client,
                "check_in": today + timedelta(days=1),
                "check_out": today + timedelta(days=4),
                "guests": 2,
                "status": Reservation.Status.OCZEKUJE_NA_PLATNOSC,
                "notes": "Przyjazd w godzinach wieczornych",
                "payment": ("PENDING", "BLIK", None),
                "expires_in": 30,
            },
            {
                "suffix": "900005",
                "room": rooms["202"],
                "client": second_client,
                "check_in": today + timedelta(days=5),
                "check_out": today + timedelta(days=7),
                "guests": 3,
                "status": Reservation.Status.ANULOWANA,
                "notes": "Anulacja rezerwacji przez klienta — zwrot środków na kartę",
                "payment": ("REFUNDED", "Karta płatnicza", today - timedelta(days=6)),
            },
            {
                "suffix": "900006",
                "room": rooms["302"],
                "client": client,
                "check_in": today - timedelta(days=10),
                "check_out": today - timedelta(days=8),
                "guests": 2,
                "status": Reservation.Status.ZREALIZOWANA,
                "notes": "Pobyt biznesowy",
                "payment": ("COMPLETED", "Karta płatnicza", today - timedelta(days=12)),
            },
        ]

        for data in demo_reservations:
            code = f"BK-{year}-{data['suffix']}"
            if Reservation.objects.filter(code=code).exists():
                continue
            check_in = data["check_in"]
            check_out = data["check_out"]
            nights = max(1, (check_out - check_in).days)
            reservation = Reservation.objects.create(
                code=code,
                client=data["client"],
                room=data["room"],
                check_in=check_in,
                check_out=check_out,
                guests=data["guests"],
                total_price=(Decimal(nights) * data["room"].price_per_night).quantize(Decimal("0.01")),
                status=data["status"],
                notes=data["notes"],
                source="ONLINE",
                created_by=reception if data["status"] == Reservation.Status.ZAMELDOWANA else None,
                checked_in_at=(
                    timezone.now() if data["status"] == Reservation.Status.ZAMELDOWANA else None
                ),
                checked_out_at=(
                    timezone.now() if data["status"] == Reservation.Status.ZREALIZOWANA else None
                ),
                expires_at=(
                    timezone.now() + timedelta(minutes=data.get("expires_in", 30))
                    if data["status"] == Reservation.Status.OCZEKUJE_NA_PLATNOSC
                    else None
                ),
            )
            payment_status, method, paid_date = data["payment"]
            paid_at = None
            if paid_date is not None:
                paid_at = timezone.make_aware(
                    datetime.combine(paid_date, time(hour=12)),
                    timezone.get_current_timezone(),
                )
            Payment.objects.create(
                transaction_id=f"PAY-SEED-{data['suffix']}",
                reservation=reservation,
                amount=reservation.total_price,
                currency=settings.PAYMENT_CURRENCY,
                method=method,
                status=payment_status,
                paid_at=paid_at,
                refunded_at=paid_at if payment_status == "REFUNDED" else None,
                provider="seed",
                session_token=Payment.generate_session_token(),
            )

        self.stdout.write(self.style.SUCCESS("Dane demonstracyjne zostały przygotowane."))
        self.stdout.write("Konta deweloperskie (tylko środowisko lokalne):")
        self.stdout.write(f"  Klient:        jan.kowalski@example.com / {DEMO_PASSWORD_CLIENT}")
        self.stdout.write(f"  Recepcjonista: recepcja@tatrzanskiwidok.pl / {DEMO_PASSWORD_RECEPTION}")
        self.stdout.write(f"  Manager:       manager@tatrzanskiwidok.pl / {DEMO_PASSWORD_MANAGER}")
        self.stdout.write(
            f"  Manager login: {manager.login}; recepcja login: {reception.login}"
        )

    def _user(self, *, login, email, first_name, last_name, password, role, **extra):
        user = User.objects.filter(login__iexact=login).first()
        if user is None:
            user = User.objects.create_user(
                login=login,
                email=email,
                password=password,
                first_name=first_name,
                last_name=last_name,
                **extra,
            )
        else:
            changed = False
            if not user.check_password(password):
                user.set_password(password)
                changed = True
            for field, value in (
                ("email", email),
                ("first_name", first_name),
                ("last_name", last_name),
            ):
                if getattr(user, field) != value:
                    setattr(user, field, value)
                    changed = True
            for field, value in extra.items():
                if getattr(user, field) != value:
                    setattr(user, field, value)
                    changed = True
            if changed:
                user.save()
        user.assign_role(role)
        return user
