"""Usługi płatności: sesje, podpisy HMAC, webhooki i symulator bramki."""

import hashlib
import hmac
import json
import secrets
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import APIException, NotFound, PermissionDenied, ValidationError

from apps.reservations.models import Reservation
from apps.reservations.services import find_conflict, lock_rooms

from .models import Payment


class WebhookError(APIException):
    status_code = 400
    default_detail = "Nieprawidłowe zdarzenie webhooka."
    default_code = "invalid_webhook"


class SignatureError(APIException):
    status_code = 401
    default_detail = "Nieprawidłowy podpis kryptograficzny webhooka."
    default_code = "invalid_signature"


def generate_transaction_id(prefix: str = "PAY-SES") -> str:
    """Generuje unikalny identyfikator transakcji bramki (bezpieczny w URL)."""
    for _ in range(20):
        candidate = f"{prefix}-{secrets.token_hex(4).upper()}"
        if not Payment.objects.filter(transaction_id=candidate).exists():
            return candidate
    return f"{prefix}-{secrets.token_hex(8).upper()}"


def compute_signature(raw_body: bytes) -> str:
    """Oblicza podpis HMAC-SHA256 dla surowego ciała żądania."""
    secret = settings.PAYMENT_WEBHOOK_SECRET.encode("utf-8")
    return hmac.new(secret, raw_body, hashlib.sha256).hexdigest()


def signature_header(raw_body: bytes) -> str:
    """Buduje wartość nagłówka ``X-Payment-Signature``."""
    return f"sha256={compute_signature(raw_body)}"


def verify_signature(raw_body: bytes, header_value: str | None) -> bool:
    """Weryfikuje podpis w stałym czasie (odporny na timing attack)."""
    if not header_value:
        return False
    expected = header_value.strip()
    if expected.startswith("sha256="):
        expected = expected[len("sha256="):]
    if not expected:
        return False
    return hmac.compare_digest(compute_signature(raw_body), expected.lower())


def _already_processed(payment: Payment) -> dict:
    return {
        "processed": True,
        "already_processed": True,
        "payment": payment,
        "transaction_id": payment.transaction_id,
        "reservation_id": payment.reservation_id,
        "reservation_status": payment.reservation.status,
        "payment_status": payment.status,
    }


def _confirm_reservation(payment: Payment) -> None:
    """Potwierdza rezerwację po zaksięgowaniu płatności (z walidacją dostępności)."""
    from apps.reservations.services import change_status

    reservation = Reservation.objects.select_for_update().get(pk=payment.reservation_id)
    now = timezone.now()

    if reservation.status in (
        Reservation.Status.OCZEKUJE_NA_PLATNOSC,
        Reservation.Status.NOWA,
    ):
        # Jeśli minął termin płatności, pokój mógł zostać sprzedany innemu gościowi.
        if (
            reservation.status == Reservation.Status.OCZEKUJE_NA_PLATNOSC
            and reservation.expires_at
            and reservation.expires_at < now
        ):
            lock_rooms(reservation.room_id)
            conflict = find_conflict(
                reservation.room,
                reservation.check_in,
                reservation.check_out,
                exclude_reservation_id=reservation.pk,
            )
            if conflict is not None:
                payment.status = Payment.Status.REFUNDED
                payment.save(update_fields=["status", "updated_at"])
                reservation.status = Reservation.Status.ODRZUCONA
                reservation.save(update_fields=["status", "updated_at"])
                return
        change_status(reservation, Reservation.Status.POTWIERDZONA_OPLACONA)
        return

    if reservation.status in (Reservation.Status.ANULOWANA, Reservation.Status.ODRZUCONA):
        # Płatność spóźniona: potwierdzenie wyłącznie po ponownej walidacji terminu.
        lock_rooms(reservation.room_id)
        conflict = find_conflict(
            reservation.room,
            reservation.check_in,
            reservation.check_out,
            exclude_reservation_id=reservation.pk,
        )
        if conflict is None:
            reservation.status = Reservation.Status.POTWIERDZONA_OPLACONA
            reservation.save(update_fields=["status", "updated_at"])
        else:
            payment.status = Payment.Status.REFUNDED
            payment.save(update_fields=["status", "updated_at"])


@transaction.atomic
def process_payment_event(payload: dict, *, event_id: str = "") -> dict:
    """Przetwarza zdarzenie płatności w sposób atomowy i idempotentny.

    Zwraca słownik opisujący wynik; powtórne zdarzenie nie zmienia stanu
    (żadnego podwójnego księgowania przychodu).
    """
    transaction_id = str(payload.get("transaction_id") or "").strip()
    if not transaction_id:
        raise WebhookError("Brak identyfikatora transakcji.")

    payment = (
        Payment.objects.select_for_update()
        .select_related("reservation", "reservation__room")
        .filter(transaction_id=transaction_id)
        .first()
    )
    if payment is None:
        raise NotFound("Nie znaleziono transakcji o podanym identyfikatorze.")

    status = str(payload.get("status") or "").upper()
    if status not in {"COMPLETED", "FAILED", "REFUNDED"}:
        raise WebhookError("Nieobsługiwany status transakcji.")

    event_id = (event_id or str(payload.get("event_id") or "")).strip()
    if event_id and event_id == payment.last_event_id:
        return _already_processed(payment)

    # Idempotencja: powtórzenie zdarzenia nie zmienia stanu.
    if status == payment.status and (
        status != Payment.Status.COMPLETED or payment.paid_at is not None
    ):
        if event_id:
            payment.last_event_id = event_id
            payment.save(update_fields=["last_event_id", "updated_at"])
        return _already_processed(payment)
    if payment.status == Payment.Status.REFUNDED and status == Payment.Status.COMPLETED:
        return _already_processed(payment)

    amount_raw = payload.get("amount")
    if amount_raw is None:
        raise WebhookError("Brak kwoty transakcji.")
    try:
        amount = Decimal(str(amount_raw)).quantize(Decimal("0.01"))
    except Exception:  # noqa: BLE001 - walidacja formatu kwoty
        raise WebhookError("Nieprawidłowy format kwoty transakcji.")
    if amount != payment.amount:
        raise WebhookError(
            f"Kwota transakcji ({amount}) nie zgadza się z kwotą rezerwacji "
            f"({payment.amount})."
        )

    currency = str(payload.get("currency") or settings.PAYMENT_CURRENCY).upper()
    if currency != payment.currency.upper():
        raise WebhookError("Waluta transakcji nie zgadza się z walutą płatności.")

    method = str(payload.get("payment_method") or "").strip()
    if method:
        allowed = [choice[0] for choice in Payment.Method.choices]
        if method not in allowed:
            raise WebhookError("Nieznana metoda płatności.")
        payment.method = method

    now = timezone.now()
    if status == Payment.Status.COMPLETED:
        if payment.status == Payment.Status.PENDING:
            payment.status = Payment.Status.COMPLETED
            payment.paid_at = now
        payment.save()
        _confirm_reservation(payment)
    elif status == Payment.Status.FAILED:
        if payment.status == Payment.Status.PENDING:
            payment.status = Payment.Status.FAILED
        payment.save()
        reservation = Reservation.objects.select_for_update().get(pk=payment.reservation_id)
        if reservation.status == Reservation.Status.OCZEKUJE_NA_PLATNOSC:
            reservation.status = Reservation.Status.ODRZUCONA
            reservation.save(update_fields=["status", "updated_at"])
    elif status == Payment.Status.REFUNDED:
        if payment.status == Payment.Status.COMPLETED:
            payment.status = Payment.Status.REFUNDED
            payment.refunded_at = now
        payment.save()

    if event_id:
        payment.last_event_id = event_id
        payment.save(update_fields=["last_event_id", "updated_at"])

    payment.refresh_from_db()
    reservation = Reservation.objects.get(pk=payment.reservation_id)

    if status == Payment.Status.COMPLETED and payment.status == Payment.Status.COMPLETED:
        transaction.on_commit(lambda: _send_confirmation_safely(payment))
    if status == Payment.Status.REFUNDED:
        transaction.on_commit(lambda: _send_refund_safely(payment))

    return {
        "processed": True,
        "already_processed": False,
        "payment": payment,
        "transaction_id": payment.transaction_id,
        "reservation_id": reservation.id,
        "reservation_status": reservation.status,
        "payment_status": payment.status,
    }


def _send_confirmation_safely(payment: Payment) -> None:
    from apps.documents.emails import send_reservation_confirmation

    send_reservation_confirmation(payment.reservation)


def _send_refund_safely(payment: Payment) -> None:
    from apps.documents.emails import send_refund_notification

    send_refund_notification(payment.reservation)


def process_signed_webhook(raw_body: bytes, signature: str | None) -> dict:
    """Weryfikuje podpis i przetwarza zdarzenie webhooka."""
    if not verify_signature(raw_body, signature):
        raise SignatureError()
    try:
        payload = json.loads(raw_body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise WebhookError("Treść webhooka nie jest poprawnym JSON-em.")
    if not isinstance(payload, dict):
        raise WebhookError("Treść webhooka musi być obiektem JSON.")
    return process_payment_event(payload)


@transaction.atomic
def simulate_payment(
    payment: Payment,
    *,
    status: str,
    method: str | None = None,
    actor=None,
) -> dict:
    """Symuluje podpisane zdarzenie bramki (tryb demonstracyjny).

    Zdarzenie jest budowane i podpisywane po stronie serwera, a następnie
    przechodzi przez tę samą weryfikację HMAC co webhook zewnętrzny.
    """
    if not settings.PAYMENT_SIMULATOR_ENABLED:
        raise PermissionDenied("Symulator płatności jest wyłączony w tej konfiguracji.")

    reservation = payment.reservation
    payload = {
        "transaction_id": payment.transaction_id,
        "reservation_code": reservation.confirmation_number,
        "amount": str(payment.amount),
        "currency": payment.currency,
        "payment_method": method or payment.method,
        "status": status,
        "event_id": f"SIM-{secrets.token_hex(8).upper()}",
        "provider": "symulator",
    }
    raw_body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    signature = signature_header(raw_body)
    return process_signed_webhook(raw_body, signature)


def create_payment_session(reservation: Reservation, method: str | None = None) -> Payment:
    """Tworzy nową sesję płatniczą dla rezerwacji (kolejna próba płatności)."""
    if reservation.status in Reservation.TERMINAL_STATUSES:
        raise ValidationError(
            {"reservation": ["Nie można opłacić anulowanej, odrzuconej lub zakończonej rezerwacji."]}
        )
    if reservation.is_paid:
        raise ValidationError({"reservation": ["Rezerwacja jest już opłacona."]})

    allowed = [choice[0] for choice in Payment.Method.choices]
    method = method or Payment.Method.BLIK
    if method not in allowed:
        raise ValidationError({"payment_method": ["Nieznana metoda płatności."]})

    payment = Payment.objects.create(
        transaction_id=generate_transaction_id(),
        reservation=reservation,
        amount=reservation.total_price,
        currency=settings.PAYMENT_CURRENCY,
        method=method,
        status=Payment.Status.PENDING,
        session_token=Payment.generate_session_token(),
        provider="symulator",
    )
    if reservation.status == Reservation.Status.NOWA:
        reservation.status = Reservation.Status.OCZEKUJE_NA_PLATNOSC
        reservation.expires_at = timezone.now() + timedelta(
            minutes=settings.PAYMENT_EXPIRY_MINUTES
        )
        reservation.save(update_fields=["status", "expires_at", "updated_at"])
    return payment


def payment_public_data(payment: Payment) -> dict:
    """Dane płatności dla odpowiedzi API (bez tokenu sesji)."""
    from .serializers import payment_payload

    return payment_payload(payment, include_token=False)
