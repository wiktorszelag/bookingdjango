"""Fabryki danych wykorzystywane w testach automatycznych."""

import itertools
from datetime import timedelta
from decimal import Decimal

from django.utils import timezone

from apps.accounts.models import Client, Role, User
from apps.hotel.models import Room, RoomCategory
from apps.payments.models import Payment
from apps.reservations.models import Reservation

_counter = itertools.count(1)


def ensure_roles() -> dict[str, Role]:
    roles = {}
    for name in (Role.KLIENT, Role.RECEPCJONISTA, Role.MANAGER):
        role, _ = Role.objects.get_or_create(name=name)
        roles[name] = role
    return roles


def make_user(role: str = Role.KLIENT, **overrides) -> User:
    ensure_roles()
    number = next(_counter)
    data = {
        "login": f"user{number}",
        "email": f"user{number}@example.com",
        "first_name": "Jan",
        "last_name": f"Testowy{number}",
        "password": "Testowe123!",
    }
    data.update(overrides)
    password = data.pop("password")
    user = User.objects.create_user(**data, password=password)
    user.assign_role(role)
    return user


def make_client(user: User | None = None, **overrides) -> Client:
    number = next(_counter)
    data = {
        "first_name": "Anna",
        "last_name": f"Gość{number}",
        "email": f"gosc{number}@example.com",
        "phone": "+48 600 100 200",
        "address": "ul. Testowa 1, 34-500 Zakopane",
        "invoice_details": "",
    }
    data.update(overrides)
    if user is not None:
        data["user"] = user
        data.setdefault("email", user.email)
        data.setdefault("first_name", user.first_name)
        data.setdefault("last_name", user.last_name)
    return Client.objects.create(**data)


def make_category(name: str | None = None) -> RoomCategory:
    name = name or f"Kategoria {next(_counter)}"
    return RoomCategory.objects.create(name=name, description="Opis testowy")


def make_room(category: RoomCategory | None = None, **overrides) -> Room:
    number = next(_counter)
    data = {
        "number": f"{100 + number}",
        "name": f"Pokój {100 + number}",
        "category": category or make_category(),
        "capacity": 2,
        "price_per_night": Decimal("240.00"),
        "description": "Pokój testowy",
        "amenities": ["Wi-Fi", "TV"],
        "is_active": True,
    }
    data.update(overrides)
    return Room.objects.create(**data)


def make_reservation(
    room: Room | None = None,
    client: Client | None = None,
    *,
    check_in=None,
    check_out=None,
    guests: int = 1,
    status: str = Reservation.Status.POTWIERDZONA_OPLACONA,
    payment_status: str = Payment.Status.COMPLETED,
    method: str = Payment.Method.BLIK,
    total_price: Decimal | None = None,
    notes: str = "",
    create_payment: bool = True,
    paid_at=None,
    expires_at=None,
) -> Reservation:
    today = timezone.localdate()
    check_in = check_in or today + timedelta(days=10)
    check_out = check_out or check_in + timedelta(days=2)
    room = room or make_room()
    client = client or make_client()
    nights = (check_out - check_in).days
    total_price = total_price if total_price is not None else Decimal(nights) * room.price_per_night
    number = next(_counter)
    reservation = Reservation.objects.create(
        code=f"BK-TEST-{number:05d}",
        client=client,
        room=room,
        check_in=check_in,
        check_out=check_out,
        guests=guests,
        total_price=total_price,
        status=status,
        notes=notes,
        expires_at=expires_at,
    )
    if create_payment:
        if paid_at is None and payment_status in (
            Payment.Status.COMPLETED,
            Payment.Status.REFUNDED,
        ):
            paid_at = timezone.now()
        Payment.objects.create(
            transaction_id=f"PAY-TEST-{number:05d}",
            reservation=reservation,
            amount=total_price,
            currency="PLN",
            method=method,
            status=payment_status,
            paid_at=paid_at,
            refunded_at=(timezone.now() if payment_status == Payment.Status.REFUNDED else None),
            provider="test",
            session_token=f"token-{number}",
        )
    return reservation
