"""Logika biznesowa rezerwacji: dostępność, ceny, stany i ochrona przed overbookingiem."""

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
    """Konflikt terminów (HTTP 409) - pokój zajęty w wybranym przedziale."""

    status_code = 409
    default_detail = "Pokój jest już zarezerwowany w wybranym terminie."
    default_code = "reservation_conflict"


class InvalidStatusTransition(APIException):
    """Niedozwolona zmiana statusu rezerwacji (HTTP 409)."""

    status_code = 409
    default_detail = "Niedozwolona zmiana statusu rezerwacji."
    default_code = "invalid_status_transition"


def payment_deadline() -> timedelta:
    """Domyślny termin opłacenia rezerwacji (założenie implementacyjne)."""
    return timedelta(minutes=settings.PAYMENT_EXPIRY_MINUTES)


def active_blocking_filter(now: datetime | None = None) -> Q:
    """Warunek SQL dla rezerwacji faktycznie blokujących pokój.

    Rezerwacje anulowane, odrzucone i zrealizowane nie blokują terminów.
    Rezerwacje oczekujące na płatność po terminie również przestają blokować.
    """
    now = now or timezone.now()
    return Q(status__in=Reservation.BLOCKING_STATUSES) & ~Q(
        status=Reservation.Status.OCZEKUJE_NA_PLATNOSC, expires_at__lt=now
    )


def find_conflict(
    room: Room,
    check_in: date,
    check_out: date,
    exclude_reservation_id: int | None = None,
):
    """Zwraca pierwszą kolidującą rezerwację pokoju albo ``None``.

    Przedziały są półotwarte [check_in, check_out) - gość może zameldować się
    w dniu wymeldowania poprzedniego gościa.
    """
    queryset = Reservation.objects.filter(
        room=room,
        check_in__lt=check_out,
        check_out__gt=check_in,
    ).filter(active_blocking_filter())
    if exclude_reservation_id:
        queryset = queryset.exclude(pk=exclude_reservation_id)
    return queryset.order_by("check_in").first()


def rooms_availability_map(rooms, check_in: date, check_out: date) -> dict[int, bool]:
    """Zwraca mapę {id_pokoju: czy_wolny} dla listy pokoi i zakresu dat.

    Wykonywane jest jedno zapytanie SQL zamiast zapytania na każdy pokój.
    """
    room_ids = [room.id for room in rooms]
    if not room_ids:
        return {}
    conflicts = set(
        Reservation.objects.filter(
            room_id__in=room_ids,
            check_in__lt=check_out,
            check_out__gt=check_in,
        )
        .filter(active_blocking_filter())
        .values_list("room_id", flat=True)
    )
    return {room_id: room_id not in conflicts for room_id in room_ids}


def is_room_available(
    room: Room,
    check_in: date,
    check_out: date,
    exclude_reservation_id: int | None = None,
) -> bool:
    """Czy pokój jest wolny w podanym przedziale (bez blokady wiersza)."""
    if not check_in or not check_out or check_out <= check_in:
        return False
    return find_conflict(room, check_in, check_out, exclude_reservation_id) is None


def validate_stay(check_in: date, check_out: date, guests: int, room: Room) -> None:
    """Waliduje daty pobytu i liczbę gości względem pojemności pokoju."""
    errors: dict[str, list[str]] = {}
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


def calculate_total(room: Room, check_in: date, check_out: date) -> Decimal:
    """Cena = liczba dób * cena za dobę (kwota wyliczana wyłącznie na serwerze)."""
    nights = (check_out - check_in).days
    if nights <= 0:
        raise ValidationError(
            {"check_out": ["Data wymeldowania musi być późniejsza niż data zameldowania."]}
        )
    return (Decimal(nights) * room.price_per_night).quantize(Decimal("0.01"))


def generate_code() -> str:
    """Generuje unikalny kod rezerwacji w formacie BK-RRRR-XXXXXX."""
    year = timezone.localdate().year
    for _ in range(20):
        code = f"BK-{year}-{secrets.randbelow(900000) + 100000}"
        if not Reservation.objects.filter(code=code).exists():
            return code
    # Awaryjnie kod o większej entropii, jeśli pula 6 cyfr jest wyczerpana.
    return f"BK-{year}-{secrets.token_hex(4).upper()}"


def lock_rooms(*room_ids: int) -> dict[int, Room]:
    """Blokuje wiersze pokoi w deterministycznej kolejności (ochrona deadlocków)."""
    locked: dict[int, Room] = {}
    for room_id in sorted({int(rid) for rid in room_ids}):
        locked[room_id] = Room.objects.select_for_update().get(pk=room_id)
    return locked


def _create_payment(reservation: Reservation, method: str) -> "object":
    from apps.payments.models import Payment
    from apps.payments.services import generate_transaction_id

    return Payment.objects.create(
        transaction_id=generate_transaction_id(),
        reservation=reservation,
        amount=reservation.total_price,
        currency=settings.PAYMENT_CURRENCY,
        method=method,
        status=Payment.Status.PENDING,
        session_token=Payment.generate_session_token(),
        provider="symulator",
    )


@transaction.atomic
def create_reservation(
    *,
    room: Room,
    client,
    check_in: date,
    check_out: date,
    guests: int,
    notes: str = "",
    method: str = "BLIK",
    source: str = "ONLINE",
    status: str | None = None,
    actor=None,
):
    """Tworzy rezerwację w sposób bezpieczny dla współbieżności.

    Wiersz pokoju jest blokowany przez ``SELECT ... FOR UPDATE`` przed
    sprawdzeniem dostępności i zapisem, dzięki czemu dwa równoległe żądania
    nie mogą zarezerwować tego samego pokoju na przecinające się terminy.
    """
    from apps.payments.models import Payment
    from apps.payments.services import generate_transaction_id

    locked = lock_rooms(room.pk)[room.pk]

    if not locked.is_active:
        raise ValidationError(
            {"room": ["Pokój jest wyłączony z oferty i nie może być zarezerwowany."]}
        )
    validate_stay(check_in, check_out, guests, locked)
    conflict = find_conflict(locked, check_in, check_out)
    if conflict is not None:
        raise ReservationConflict(
            f"Pokój {locked.number} jest zajęty w terminie "
            f"{conflict.check_in:%Y-%m-%d} – {conflict.check_out:%Y-%m-%d}."
        )

    status = status or Reservation.Status.OCZEKUJE_NA_PLATNOSC
    total_price = calculate_total(locked, check_in, check_out)
    expires_at = (
        timezone.now() + payment_deadline()
        if status == Reservation.Status.OCZEKUJE_NA_PLATNOSC
        else None
    )

    reservation = None
    for attempt in range(5):
        try:
            with transaction.atomic():
                reservation = Reservation.objects.create(
                    code=generate_code(),
                    client=client,
                    room=locked,
                    check_in=check_in,
                    check_out=check_out,
                    guests=guests,
                    total_price=total_price,
                    status=status,
                    notes=notes,
                    source=source,
                    expires_at=expires_at,
                    created_by=actor if getattr(actor, "is_authenticated", False) else None,
                    checked_in_at=(
                        timezone.now()
                        if status == Reservation.Status.ZAMELDOWANA
                        else None
                    ),
                )
            break
        except IntegrityError:
            if attempt == 4:
                raise
    if reservation is None:  # pragma: no cover - zabezpieczenie typów
        raise APIException("Nie udało się utworzyć rezerwacji.")

    if status == Reservation.Status.ZAMELDOWANA:
        Payment.objects.create(
            transaction_id=generate_transaction_id("PAY-REC"),
            reservation=reservation,
            amount=reservation.total_price,
            currency=settings.PAYMENT_CURRENCY,
            method=method,
            status=Payment.Status.COMPLETED,
            paid_at=timezone.now(),
            session_token=Payment.generate_session_token(),
            provider="recepcja",
        )
    else:
        _create_payment(reservation, method)
    return reservation


@transaction.atomic
def update_reservation(
    reservation: Reservation,
    *,
    room: Room | None = None,
    check_in: date | None = None,
    check_out: date | None = None,
    guests: int | None = None,
    notes: str | None = None,
    client_data: dict | None = None,
    actor=None,
) -> Reservation:
    """Aktualizuje dane rezerwacji z ponowną walidacją dostępności i ceny."""
    new_room = room or reservation.room
    new_check_in = check_in or reservation.check_in
    new_check_out = check_out or reservation.check_out
    new_guests = guests if guests is not None else reservation.guests

    locked = lock_rooms(reservation.room_id, new_room.pk)

    if not new_room.is_active and new_room.pk != reservation.room_id:
        raise ValidationError({"room": ["Pokój jest wyłączony z oferty."]})
    if not locked[new_room.pk].is_active and reservation.status not in (
        Reservation.Status.ZAMELDOWANA,
        Reservation.Status.ZREALIZOWANA,
    ):
        raise ValidationError({"room": ["Pokój jest wyłączony z oferty."]})

    validate_stay(new_check_in, new_check_out, new_guests, new_room)

    blocking_status = reservation.status in Reservation.BLOCKING_STATUSES
    if blocking_status:
        conflict = find_conflict(
            new_room, new_check_in, new_check_out, exclude_reservation_id=reservation.pk
        )
        if conflict is not None:
            raise ReservationConflict(
                "Wybrany pokój jest zajęty w nowym przedziale dat (kolizja terminów)."
            )

    reservation.room = new_room
    reservation.check_in = new_check_in
    reservation.check_out = new_check_out
    reservation.guests = new_guests
    if blocking_status or reservation.status == Reservation.Status.ANULOWANA:
        # Cena jest przeliczana tylko dla rezerwacji, które nadal obowiązują;
        # dla historycznych rekordów zachowujemy pierwotną wartość.
        if reservation.status not in Reservation.TERMINAL_STATUSES:
            reservation.total_price = calculate_total(new_room, new_check_in, new_check_out)
    if notes is not None:
        reservation.notes = notes

    if client_data:
        client = reservation.client
        for field in ("first_name", "last_name", "email", "phone", "address", "invoice_details"):
            if field in client_data and client_data[field] is not None:
                setattr(client, field, client_data[field])
        client.save()

    reservation.save()

    # Kwota oczekującej płatności musi odpowiadać nowej cenie pobytu.
    pending_payment = (
        reservation.payments.filter(status="PENDING").order_by("-created_at", "-id").first()
    )
    if pending_payment is not None and reservation.status not in Reservation.TERMINAL_STATUSES:
        pending_payment.amount = reservation.total_price
        pending_payment.save(update_fields=["amount", "updated_at"])
    return reservation


#: Dozwolone przejścia pomiędzy statusami rezerwacji.
ALLOWED_TRANSITIONS: dict[str, set[str]] = {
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


def can_transition(current: str, target: str) -> bool:
    return target in ALLOWED_TRANSITIONS.get(current, set())


@transaction.atomic
def change_status(
    reservation: Reservation,
    target: str,
    *,
    actor=None,
    reason: str = "",
) -> Reservation:
    """Zmienia status rezerwacji zgodnie z jawnym grafem przejść.

    Efekty uboczne (zwrot płatności, rozliczenie płatności przy potwierdzeniu)
    wykonywane są w tej samej transakcji bazodanowej.
    """
    from apps.payments.models import Payment

    reservation = Reservation.objects.select_for_update().get(pk=reservation.pk)
    if target not in Reservation.Status.values:
        raise ValidationError({"status": ["Nieznany status rezerwacji."]})
    if target == reservation.status:
        return reservation
    if not can_transition(reservation.status, target):
        raise InvalidStatusTransition(
            f"Nie można zmienić statusu z {reservation.status} na {target}."
        )

    now = timezone.now()
    if target == Reservation.Status.POTWIERDZONA_OPLACONA:
        # Potwierdzenie wymaga rozliczonej płatności (webhook, recepcja lub manager).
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
        reservation.checked_in_at = now
    elif target == Reservation.Status.ZREALIZOWANA:
        reservation.checked_out_at = now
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
    """Zwraca środki z opłaconej rezerwacji (pełny zwrot - założenie projektu)."""
    from apps.payments.models import Payment

    completed = reservation.payments.filter(status=Payment.Status.COMPLETED)
    for payment in completed:
        payment.status = Payment.Status.REFUNDED
        payment.refunded_at = now
        payment.save(update_fields=["status", "refunded_at", "updated_at"])


def resolve_client(user, client_data: dict):
    """Zwraca (lub tworzy) profil klienta dla rezerwacji.

    * zalogowany klient - aktualizuje własny profil i używa go,
    * personel - tworzy/wyszukuje profil gościa po adresie e-mail,
    * gość anonimowy - tworzy profil bez powiązanego konta.
    """
    from apps.accounts.models import Client

    client_data = client_data or {}
    first_name = str(client_data.get("imie", "")).strip()
    last_name = str(client_data.get("nazwisko", "")).strip()
    email = str(client_data.get("email", "")).strip().lower()
    phone = str(client_data.get("telefon", "")).strip()
    address = str(client_data.get("adres", "")).strip()
    invoice_details = str(client_data.get("daneFaktury", "") or "").strip()

    if user is not None and getattr(user, "is_authenticated", False):
        profile = Client.objects.filter(user=user).first()
        if profile is not None:
            profile.first_name = first_name or profile.first_name
            profile.last_name = last_name or profile.last_name
            profile.email = email or profile.email
            profile.phone = phone or profile.phone
            profile.address = address or profile.address
            profile.invoice_details = invoice_details
            profile.save()
            return profile
        return Client.objects.create(
            user=user,
            first_name=first_name,
            last_name=last_name,
            email=email,
            phone=phone,
            address=address,
            invoice_details=invoice_details,
        )

    existing = Client.objects.filter(email__iexact=email, user__isnull=True).first()
    if existing is not None:
        existing.first_name = first_name
        existing.last_name = last_name
        existing.phone = phone
        existing.address = address
        existing.invoice_details = invoice_details
        existing.save()
        return existing
    return Client.objects.create(
        first_name=first_name,
        last_name=last_name,
        email=email,
        phone=phone,
        address=address,
        invoice_details=invoice_details,
    )


@transaction.atomic
def expire_reservation(reservation: Reservation) -> bool:
    """Odrzuca nieopłaconą rezerwację po terminie i zwalnia pokój."""
    from apps.payments.models import Payment

    reservation = Reservation.objects.select_for_update().get(pk=reservation.pk)
    if reservation.status != Reservation.Status.OCZEKUJE_NA_PLATNOSC:
        return False
    if not reservation.expires_at or reservation.expires_at > timezone.now():
        return False

    for payment in reservation.payments.filter(status=Payment.Status.PENDING):
        payment.status = Payment.Status.FAILED
        payment.save(update_fields=["status", "updated_at"])
    reservation.status = Reservation.Status.ODRZUCONA
    reservation.save(update_fields=["status", "updated_at"])
    return True
