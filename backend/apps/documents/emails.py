"""Wysyłka wiadomości e-mail z dokumentami rezerwacji.

Domyślnie używany jest backend konsolowy (``EMAIL_BACKEND=console``), więc wiadomości
są wypisywane w logach kontenera, a nie faktycznie dostarczane. Konfiguracja SMTP
opisana jest w README.
"""

import logging

from django.conf import settings
from django.core.mail import EmailMessage

from .pdf import build_payment_confirmation_pdf, build_voucher_pdf

logger = logging.getLogger(__name__)


def _send(subject: str, body: str, recipient: str, attachments: list[tuple[str, bytes, str]]) -> bool:
    if not recipient:
        return False
    message = EmailMessage(subject, body, settings.DEFAULT_FROM_EMAIL, [recipient])
    for filename, content, mimetype in attachments:
        message.attach(filename, content, mimetype)
    try:
        message.send(fail_silently=False)
        logger.info("Wysłano wiadomość e-mail do %s (temat: %s)", recipient, subject)
        return True
    except Exception:  # noqa: BLE001 - błąd poczty nie może psuć transakcji
        logger.exception("Nie udało się wysłać wiadomości e-mail do %s", recipient)
        return False


def send_reservation_confirmation(reservation) -> bool:
    """Wysyła potwierdzenie rezerwacji z voucher em PDF."""
    client = reservation.client
    subject = (
        f"Potwierdzenie rezerwacji {reservation.confirmation_number} — "
        f"{settings.HOTEL_INFO['nazwa']}"
    )
    body = (
        f"Szanowna Pani / Szanowny Panie {client.first_name} {client.last_name},\n\n"
        f"dokonano rezerwacji w {settings.HOTEL_INFO['nazwa']}.\n\n"
        f"Kod rezerwacji: {reservation.confirmation_number}\n"
        f"Pokój: {reservation.room.name} (nr {reservation.room.number})\n"
        f"Termin: {reservation.check_in:%d.%m.%Y} – {reservation.check_out:%d.%m.%Y}\n"
        f"Liczba gości: {reservation.guests}\n"
        f"Kwota: {reservation.total_price} {settings.PAYMENT_CURRENCY}\n\n"
        f"W załączniku znajduje się elektroniczny voucher rezerwacyjny.\n\n"
        f"Pozdrawiamy,\n{settings.HOTEL_INFO['nazwa']}\n"
        f"{settings.HOTEL_INFO['adres']}, tel. {settings.HOTEL_INFO['telefon']}\n"
    )
    attachments = [
        (f"voucher-{reservation.code}.pdf", build_voucher_pdf(reservation), "application/pdf")
    ]
    payment = reservation.latest_payment()
    if payment and payment.status == "COMPLETED":
        attachments.append(
            (
                f"potwierdzenie-{payment.transaction_id}.pdf",
                build_payment_confirmation_pdf(payment),
                "application/pdf",
            )
        )
    return _send(subject, body, client.email, attachments)


def send_refund_notification(reservation) -> bool:
    """Informuje gościa o zwrocie środków po anulowaniu rezerwacji."""
    client = reservation.client
    subject = f"Zwrot płatności za rezerwację {reservation.confirmation_number}"
    body = (
        f"Szanowna Pani / Szanowny Panie {client.first_name} {client.last_name},\n\n"
        f"rezerwacja {reservation.confirmation_number} została anulowana, a dokonana "
        f"płatność została oznaczona jako zwrócona (REFUNDED).\n"
        f"Kwota zwrotu: {reservation.total_price} {settings.PAYMENT_CURRENCY}.\n\n"
        f"Pozdrawiamy,\n{settings.HOTEL_INFO['nazwa']}\n"
    )
    return _send(subject, body, client.email, [])


def send_walk_in_confirmation(reservation) -> bool:
    """Potwierdzenie rezerwacji recepcyjnej (walk-in)."""
    return send_reservation_confirmation(reservation)
