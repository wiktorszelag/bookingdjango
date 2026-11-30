"""Logika płatności: sesje, podpisy HMAC, webhooki i symulator bramki."""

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
from apps.reservations.services import change_status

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
    """Generuje unikalny identyfikator transakcji (bezpieczny w adresie URL)."""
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
    return f"sha256={compute_signature(raw_body)}"


def verify_signature(raw_body: bytes, header_value: str | None) -> bool:
    """Porównuje podpis w stałym czasie (ochrona przed timing attack)."""
    if not header_value:
        return False
    expected = header_value.strip()
    if expected.startswith("sha256="):
        expected = expected[len("sha256="):]
    return bool(expected) and hmac.compare_digest(
        compute_signature(raw_body), expected.lower()
    )


def _already_processed(payment: Payment) -> dict:
    return {
        "already_processed": True,
        "payment": payment,
        "reservation_id": payment.reservation_id,
        "reservation_status": payment.reservation.status,
        "payment_status": payment.status,
    }


def _apply_completed(payment: Payment) -> None:
    """Zaksięgowanie płatności.

    Anulowanej/odrzuconej rezerwacji nie przywracamy - spóźniona wpłata jest
    oznaczana jako zwrócona. Rezerwacja po terminie płatności jest odrzucana,
    a środki zwracane. Dzięki temu opóźniony webhook nie wskrzesza rezerwacji.
    """
    reservation = Reservation.objects.select_for_update().get(pk=payment.reservation_id)
    now = timezone.now()

    if reservation.status in Reservation.TERMINAL_STATUSES:
        payment.status = Payment.Status.REFUNDED
        payment.refunded_at = now
        payment.save(update_fields=["status", "refunded_at", "updated_at"])
        return

    if (
        reservation.status == Reservation.Status.OCZEKUJE_NA_PLATNOSC
        and reservation.expires_at
        and reservation.expires_at < now
    ):
        reservation.status = Reservation.Status.ODRZUCONA
        reservation.save(update_fields=["status", "updated_at"])
        payment.status = Payment.Status.REFUNDED
        payment.refunded_at = now
        payment.save(update_fields=["status", "refunded_at", "updated_at"])
        return

    payment.status = Payment.Status.COMPLETED
    payment.paid_at = now
    payment.save(update_fields=["status", "paid_at", "updated_at"])
    if reservation.status in (
        Reservation.Status.NOWA,
        Reservation.Status.OCZEKUJE_NA_PLATNOSC,
    ):
        change_status(reservation, Reservation.Status.POTWIERDZONA_OPLACONA)


@transaction.atomic
def process_payment_event(payload: dict) -> dict:
    """Przetwarza zdarzenie płatności atomowo i idempotentnie."""
    transaction_id = str(payload.get("transaction_id") or "").strip()
    if not transaction_id:
        raise WebhookError("Brak identyfikatora transakcji.")

    payment = (
        Payment.objects.select_for_update()
        .select_related("reservation")
        .filter(transaction_id=transaction_id)
        .first()
    )
    if payment is None:
        raise NotFound("Nie znaleziono transakcji o podanym identyfikatorze.")

    status = str(payload.get("status") or "").upper()
    if status not in {"COMPLETED", "FAILED", "REFUNDED"}:
        raise WebhookError("Nieobsługiwany status transakcji.")

    # Powtórzone zdarzenie nie zmienia stanu ani nie księguje przychodu drugi raz.
    if status == payment.status and (
        status != Payment.Status.COMPLETED or payment.paid_at is not None
    ):
        return _already_processed(payment)
    if payment.status == Payment.Status.REFUNDED and status == Payment.Status.COMPLETED:
        return _already_processed(payment)

    try:
        amount = Decimal(str(payload.get("amount"))).quantize(Decimal("0.01"))
    except Exception:  # noqa: BLE001 - walidacja formatu kwoty
        raise WebhookError("Brak lub nieprawidłowy format kwoty transakcji.")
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
        if method not in [value for value, _ in Payment.Method.choices]:
            raise WebhookError("Nieznana metoda płatności.")
        payment.method = method

    now = timezone.now()
    if status == Payment.Status.COMPLETED:
        if payment.status == Payment.Status.PENDING:
            _apply_completed(payment)
        elif payment.status != Payment.Status.COMPLETED:
            payment.save(update_fields=["method", "updated_at"])
    elif status == Payment.Status.FAILED:
        if payment.status == Payment.Status.PENDING:
            payment.status = Payment.Status.FAILED
            payment.save(update_fields=["status", "method", "updated_at"])
            reservation = Reservation.objects.select_for_update().get(
                pk=payment.reservation_id
            )
            if reservation.status == Reservation.Status.OCZEKUJE_NA_PLATNOSC:
                reservation.status = Reservation.Status.ODRZUCONA
                reservation.save(update_fields=["status", "updated_at"])
    elif status == Payment.Status.REFUNDED:
        if payment.status == Payment.Status.COMPLETED:
            payment.status = Payment.Status.REFUNDED
            payment.refunded_at = now
            payment.save(update_fields=["status", "refunded_at", "updated_at"])

    payment.refresh_from_db()
    reservation = Reservation.objects.get(pk=payment.reservation_id)

    if payment.status == Payment.Status.COMPLETED and status == Payment.Status.COMPLETED:
        transaction.on_commit(lambda: _send_email(payment, "confirmation"))
    if status == Payment.Status.REFUNDED and payment.status == Payment.Status.REFUNDED:
        transaction.on_commit(lambda: _send_email(payment, "refund"))

    return {
        "already_processed": False,
        "payment": payment,
        "reservation_id": reservation.id,
        "reservation_status": reservation.status,
        "payment_status": payment.status,
    }


def _send_email(payment: Payment, kind: str) -> None:
    from apps.reservations.emails import send_refund_notification, send_reservation_confirmation

    if kind == "refund":
        send_refund_notification(payment.reservation)
    else:
        send_reservation_confirmation(payment.reservation)


def process_signed_webhook(raw_body: bytes, signature: str | None) -> dict:
    """Weryfikuje podpis HMAC i przetwarza zdarzenie."""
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
def simulate_payment(payment: Payment, *, status: str, method: str | None = None) -> dict:
    """Buduje i podpisuje zdarzenie bramki (tylko tryb demonstracyjny).

    Zdarzenie przechodzi przez tę samą weryfikację HMAC co webhook zewnętrzny.
    """
    if not settings.PAYMENT_SIMULATOR_ENABLED:
        raise PermissionDenied("Symulator płatności jest wyłączony w tej konfiguracji.")

    payload = {
        "transaction_id": payment.transaction_id,
        "reservation_code": payment.reservation.confirmation_number,
        "amount": str(payment.amount),
        "currency": payment.currency,
        "payment_method": method or payment.method,
        "status": status,
    }
    raw_body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return process_signed_webhook(raw_body, signature_header(raw_body))


def create_payment_session(reservation: Reservation, method: str | None = None) -> Payment:
    """Tworzy kolejną sesję płatniczą dla rezerwacji."""
    if reservation.status in Reservation.TERMINAL_STATUSES:
        raise ValidationError(
            {"reservation": ["Nie można opłacić anulowanej, odrzuconej lub zakończonej rezerwacji."]}
        )
    if reservation.is_paid:
        raise ValidationError({"reservation": ["Rezerwacja jest już opłacona."]})

    method = method or Payment.Method.BLIK
    if method not in [value for value, _ in Payment.Method.choices]:
        raise ValidationError({"payment_method": ["Nieznana metoda płatności."]})

    payment = Payment.objects.create(
        transaction_id=generate_transaction_id(),
        reservation=reservation,
        amount=reservation.total_price,
        currency=settings.PAYMENT_CURRENCY,
        method=method,
        status=Payment.Status.PENDING,
        session_token=Payment.generate_session_token(),
    )
    if reservation.status == Reservation.Status.NOWA:
        reservation.status = Reservation.Status.OCZEKUJE_NA_PLATNOSC
        reservation.expires_at = timezone.now() + timedelta(
            minutes=settings.PAYMENT_EXPIRY_MINUTES
        )
        reservation.save(update_fields=["status", "expires_at", "updated_at"])
    return payment
