"""Logika rezerwacji: dostępność, ceny, statusy i ochrona przed overbookingiem."""

import secrets
from datetime import date, datetime, timedelta
from decimal import Decimal

from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework.exceptions import APIException, ValidationError

from apps.hotel.models import Room

from .models import Reservation


class ReservationConflict(APIException):
    """Konflikt terminów (HTTP 409)."""

    status_code = 409
    default_detail = "Pokój jest już zarezerwowany w wybranym terminie."
    default_code = "reservation_conflict"


class InvalidStatusTransition(APIException):
    """Niedozwolona zmiana statusu rezerwacji (HTTP 409)."""

    status_code = 409
    default_detail = "Niedozwolona zmiana statusu rezerwacji."
    default_code = "invalid_status_transition"


def active_blocking_filter(now: datetime | None = None) -> Q:
    """Rezerwacje faktycznie blokujące pokój.

    Anulowane, odrzucone i zrealizowane nie blokują terminów. Rezerwacja
    oczekująca na płatność po terminie również przestaje blokować pokój.
    """
    now = now or timezone.now()
    return Q(status__in=Reservation.BLOCKING_STATUSES) & ~Q(
        status=Reservation.Status.OCZEKUJE_NA_PLATNOSC, expires_at__lt=now
    )


def find_conflict(room, check_in: date, check_out: date, exclude_reservation_id=None):
    """Pierwsza kolidująca rezerwacja pokoju (przedziały półotwarte)."""
    queryset = Reservation.objects.filter(
        room=room, check_in__lt=check_out, check_out__gt=check_in
    ).filter(active_blocking_filter())
    if exclude_reservation_id:
        queryset = queryset.exclude(pk=exclude_reservation_id)
    return queryset.order_by("check_in").first()


def rooms_availability_map(rooms, check_in: date, check_out: date) -> dict[int, bool]:
    """Mapa {id_pokoju: czy_wolny} - jedno zapytanie SQL dla całego katalogu."""
    room_ids = [room.id for room in rooms]
    if not room_ids:
        return {}
    conflicts = set(
        Reservation.objects.filter(
            room_id__in=room_ids, check_in__lt=check_out, check_out__gt=check_in
        )
        .filter(active_blocking_filter())
        .values_list("room_id", flat=True)
    )
    return {room_id: room_id not in conflicts for room_id in room_ids}


def validate_stay(check_in: date, check_out: date, guests: int, room) -> None:
    """Waliduje daty i liczbę gości względem pojemności pokoju."""
    errors = {}
    if not isinstance(check_in, date) or not isinstance(check_out, date):
        errors["check_in"] = ["Podaj poprawną datę zameldowania i wymeldowania."]
    elif check_out <= check_in:
        errors["check_out"] = ["Data wymeldowania musi być późniejsza niż data zameldowania."]
    if isinstance(guests, bool) or not isinstance(guests, int) or guests < 1:
        errors["guests"] = ["Liczba gości musi być większa od zera."]
    elif room and guests > room.capacity:
        errors["guests"] = [
            f"Pokój {room.number} może pomieścić maksymalnie {room.capacity} osób."
        ]
    if errors:
        raise ValidationError(errors)


def calculate_total(room, check_in: date, check_out: date) -> Decimal:
    """Cena = liczba dób × cena za dobę (wyłącznie po stronie serwera)."""
    nights = (check_out - check_in).days
    if nights <= 0:
        raise ValidationError(
            {"check_out": ["Data wymeldowania musi być późniejsza niż data zameldowania."]}
        )
    return (Decimal(nights) * room.price_per_night).quantize(Decimal("0.01"))


def generate_code() -> str:
    """Unikalny kod rezerwacji w formacie BK-RRRR-XXXX (4 cyfry)."""
    year = timezone.localdate().year
    for _ in range(50):
        code = f"BK-{year}-{secrets.randbelow(9000) + 1000}"
        if not Reservation.objects.filter(code=code).exists():
            return code
    raise APIException("Brak wolnych numerów potwierdzenia. Spróbuj ponownie.")


def _create_payment(reservation: Reservation, method: str, status: str) -> None:
    from apps.payments.models import Payment
    from apps.payments.payments_service import generate_transaction_id

    Payment.objects.create(
        transaction_id=generate_transaction_id(
            "PAY-REC" if status == Payment.Status.COMPLETED else "PAY-SES"
        ),
        reservation=reservation,
        amount=reservation.total_price,
        currency=settings.PAYMENT_CURRENCY,
        method=method,
        status=status,
        paid_at=timezone.now() if status == Payment.Status.COMPLETED else None,
        session_token=Payment.generate_session_token(),
    )


@transaction.atomic
def create_reservation(
    *,
    room,
    client,
    check_in: date,
    check_out: date,
    guests: int,
    notes: str = "",
    method: str = "BLIK",
    status: str | None = None,
    actor=None,
):
    """Tworzy rezerwację z blokadą wiersza pokoju (ochrona przed overbookingiem)."""
    locked = Room.objects.select_for_update().get(pk=room.pk)

    if not locked.is_active:
        raise ValidationError({"room": ["Pokój jest wyłączony z oferty."]})
    validate_stay(check_in, check_out, guests, locked)
    conflict = find_conflict(locked, check_in, check_out)
    if conflict is not None:
        raise ReservationConflict(
            f"Pokój {locked.number} jest zajęty w terminie "
            f"{conflict.check_in:%Y-%m-%d} – {conflict.check_out:%Y-%m-%d}."
        )

    status = status or Reservation.Status.OCZEKUJE_NA_PLATNOSC
    expires_at = (
        timezone.now() + timedelta(minutes=settings.PAYMENT_EXPIRY_MINUTES)
        if status == Reservation.Status.OCZEKUJE_NA_PLATNOSC
        else None
    )

    reservation = None
    for _ in range(5):
        try:
            reservation = Reservation.objects.create(
                code=generate_code(),
                client=client,
                room=locked,
                check_in=check_in,
                check_out=check_out,
                guests=guests,
                total_price=calculate_total(locked, check_in, check_out),
                status=status,
                notes=notes,
                expires_at=expires_at,
                created_by=actor if getattr(actor, "is_authenticated", False) else None,
            )
            break
        except IntegrityError:
            continue
    if reservation is None:
        raise APIException("Nie udało się utworzyć rezerwacji.")

    from apps.payments.models import Payment

    _create_payment(
        reservation,
        method,
        Payment.Status.COMPLETED
        if status == Reservation.Status.ZAMELDOWANA
        else Payment.Status.PENDING,
    )
    return reservation


@transaction.atomic
def update_reservation(
    reservation: Reservation,
    *,
    room=None,
    check_in: date | None = None,
    check_out: date | None = None,
    guests: int | None = None,
    notes: str | None = None,
    client_data: dict | None = None,
) -> Reservation:
    """Edycja rezerwacji z ponowną walidacją terminu i ceny."""
    new_room = room or reservation.room
    new_check_in = check_in or reservation.check_in
    new_check_out = check_out or reservation.check_out
    new_guests = guests if guests is not None else reservation.guests
    locked = {
        room_id: Room.objects.select_for_update().get(pk=room_id)
        for room_id in sorted({reservation.room_id, new_room.pk})
    }
    new_room = locked[new_room.pk]

    if not new_room.is_active and reservation.status not in (
        Reservation.Status.ZAMELDOWANA,
        Reservation.Status.ZREALIZOWANA,
    ):
        raise ValidationError({"room": ["Pokój jest wyłączony z oferty."]})
    validate_stay(new_check_in, new_check_out, new_guests, new_room)

    if reservation.status in Reservation.BLOCKING_STATUSES:
        if find_conflict(
            new_room, new_check_in, new_check_out, exclude_reservation_id=reservation.pk
        ):
            raise ReservationConflict(
                "Wybrany pokój jest zajęty w nowym przedziale dat (kolizja terminów)."
            )

    reservation.room = new_room
    reservation.check_in = new_check_in
    reservation.check_out = new_check_out
    reservation.guests = new_guests
    if reservation.status not in Reservation.TERMINAL_STATUSES:
        reservation.total_price = calculate_total(new_room, new_check_in, new_check_out)
    if notes is not None:
        reservation.notes = notes
    if client_data:
        for field in ("first_name", "last_name", "email", "phone", "address", "invoice_details"):
            if client_data.get(field) is not None:
                setattr(reservation.client, field, client_data[field])
        reservation.client.save()
    reservation.save()

    pending = reservation.payments.filter(status="PENDING").first()
    if pending and reservation.status not in Reservation.TERMINAL_STATUSES:
        pending.amount = reservation.total_price
        pending.save(update_fields=["amount", "updated_at"])
    return reservation


ALLOWED_TRANSITIONS = {
    Reservation.Status.NOWA: {
        Reservation.Status.OCZEKUJE_NA_PLATNOSC,
        Reservation.Status.POTWIERDZONA_OPLACONA,
        Reservation.Status.ANULOWANA,
        Reservation.Status.ODRZUCONA,
    },
    Reservation.Status.OCZEKUJE_NA_PLATNOSC: {
        Reservation.Status.POTWIERDZONA_OPLACONA,
        Reservation.Status.ANULOWANA,
        Reservation.Status.ODRZUCONA,
    },
    Reservation.Status.POTWIERDZONA_OPLACONA: {
        Reservation.Status.ZAMELDOWANA,
        Reservation.Status.ANULOWANA,
    },
    Reservation.Status.ZAMELDOWANA: {Reservation.Status.ZREALIZOWANA},
    Reservation.Status.ZREALIZOWANA: set(),
    Reservation.Status.ANULOWANA: set(),
    Reservation.Status.ODRZUCONA: set(),
}


@transaction.atomic
def change_status(reservation: Reservation, target: str) -> Reservation:
    """Zmienia status zgodnie z diagramem stanów; efekty w jednej transakcji."""
    from apps.payments.models import Payment

    reservation = Reservation.objects.select_for_update().get(pk=reservation.pk)
    if target not in Reservation.Status.values:
        raise ValidationError({"status": ["Nieznany status rezerwacji."]})
    if target == reservation.status:
        return reservation
    if target not in ALLOWED_TRANSITIONS.get(reservation.status, set()):
        raise InvalidStatusTransition(
            f"Nie można zmienić statusu z {reservation.status} na {target}."
        )

    now = timezone.now()
    if target == Reservation.Status.POTWIERDZONA_OPLACONA:
        latest = reservation.latest_payment()
        if latest and latest.status == Payment.Status.PENDING:
            latest.status = Payment.Status.COMPLETED
            latest.paid_at = now
            latest.save(update_fields=["status", "paid_at", "updated_at"])
        elif not latest or latest.status not in (
            Payment.Status.COMPLETED,
            Payment.Status.REFUNDED,
        ):
            raise ValidationError(
                {"status": ["Brak zaksięgowanej płatności dla tej rezerwacji."]}
            )
    elif target == Reservation.Status.ZAMELDOWANA:
        if reservation.check_in > timezone.localdate():
            raise ValidationError(
                {"status": ["Nie można zameldować gościa przed datą przyjazdu."]}
            )
    elif target == Reservation.Status.ANULOWANA:
        _refund_if_paid(reservation, now)
    elif target == Reservation.Status.ODRZUCONA:
        latest = reservation.latest_payment()
        if latest and latest.status == Payment.Status.PENDING:
            latest.status = Payment.Status.FAILED
            latest.save(update_fields=["status", "updated_at"])
        _refund_if_paid(reservation, now)

    reservation.status = target
    reservation.save()
    return reservation


def _refund_if_paid(reservation: Reservation, now) -> None:
    """Pełny zwrot opłaconej rezerwacji (założenie projektu)."""
    for payment in reservation.payments.filter(status="COMPLETED"):
        payment.status = "REFUNDED"
        payment.refunded_at = now
        payment.save(update_fields=["status", "refunded_at", "updated_at"])


def resolve_client(user, client_data: dict):
    """Profil klienta: konto online, gość recepcji lub gość anonimowy."""
    from apps.accounts.models import Client

    data = client_data or {}
    fields = {
        "first_name": str(data.get("imie", "")).strip(),
        "last_name": str(data.get("nazwisko", "")).strip(),
        "email": str(data.get("email", "")).strip().lower(),
        "phone": str(data.get("telefon", "")).strip(),
        "address": str(data.get("adres", "")).strip(),
        "invoice_details": str(data.get("daneFaktury", "") or "").strip(),
    }

    if user is not None and getattr(user, "is_authenticated", False):
        profile = Client.objects.filter(user=user).first()
        if profile is None:
            return Client.objects.create(user=user, **fields)
        for key, value in fields.items():
            if value:
                setattr(profile, key, value)
        profile.save()
        return profile

    profile = Client.objects.filter(email__iexact=fields["email"], user__isnull=True).first()
    if profile:
        profile.first_name = fields["first_name"]
        profile.last_name = fields["last_name"]
        profile.phone = fields["phone"]
        profile.address = fields["address"]
        profile.invoice_details = fields["invoice_details"]
        profile.save()
        return profile
    return Client.objects.create(**fields)


@transaction.atomic
def expire_reservation(reservation: Reservation) -> bool:
    """Odrzuca nieopłaconą rezerwację po terminie i zwalnia pokój."""
    reservation = Reservation.objects.select_for_update().get(pk=reservation.pk)
    if (
        reservation.status != Reservation.Status.OCZEKUJE_NA_PLATNOSC
        or not reservation.expires_at
        or reservation.expires_at > timezone.now()
    ):
        return False
    reservation.payments.filter(status="PENDING").update(status="FAILED")
    reservation.status = Reservation.Status.ODRZUCONA
    reservation.save(update_fields=["status", "updated_at"])
    return True
