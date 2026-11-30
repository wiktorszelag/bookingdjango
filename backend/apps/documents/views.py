"""Widoki generowania dokumentów PDF z kontrolą dostępu."""

from django.http import HttpResponse
from rest_framework.permissions import AllowAny
from rest_framework.views import APIView

from apps.core.permissions import IsReceptionStaff
from apps.payments.models import Payment
from apps.reservations.models import Reservation

from .pdf import (
    build_payment_confirmation_pdf,
    build_registration_card_pdf,
    build_voucher_pdf,
)


def _pdf_response(content: bytes, filename: str) -> HttpResponse:
    response = HttpResponse(content, content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    response["Cache-Control"] = "private, no-store"
    return response


def _may_access_reservation(request, reservation: Reservation) -> bool:
    """Dostęp do dokumentu: właściciel, personel hotelu lub token sesji płatniczej."""
    user = request.user
    if user and user.is_authenticated:
        if user.is_reception_staff or reservation.is_owned_by(user):
            return True
    token = request.query_params.get("token") or request.GET.get("token")
    if token:
        payments = reservation.payments.all()
        return any(payment.token_matches(token) for payment in payments)
    return False


class ReservationVoucherPDFView(APIView):
    """GET /api/reservations/{code}/voucher/ — voucher rezerwacyjny PDF."""

    permission_classes = [AllowAny]

    def get(self, request, code: str):
        normalized = str(code).lstrip("#")
        reservation = (
            Reservation.objects.select_related("client", "room", "room__category")
            .filter(code__iexact=normalized)
            .first()
        )
        if reservation is None:
            return HttpResponse(
                '{"detail": "Nie znaleziono rezerwacji o podanym kodzie."}',
                content_type="application/json",
                status=404,
            )
        if not _may_access_reservation(request, reservation):
            return HttpResponse(
                '{"detail": "Brak uprawnień do pobrania tego dokumentu."}',
                content_type="application/json",
                status=403,
            )
        content = build_voucher_pdf(reservation)
        return _pdf_response(content, f"voucher-{reservation.code}.pdf")


class PaymentInvoicePDFView(APIView):
    """GET /api/payments/{txId}/invoice/ — potwierdzenie płatności PDF."""

    permission_classes = [AllowAny]

    def get(self, request, transaction_id: str):
        payment = (
            Payment.objects.select_related(
                "reservation", "reservation__client", "reservation__room", "reservation__room__category"
            )
            .filter(transaction_id=transaction_id)
            .first()
        )
        if payment is None:
            return HttpResponse(
                '{"detail": "Nie znaleziono transakcji o podanym identyfikatorze."}',
                content_type="application/json",
                status=404,
            )
        reservation = payment.reservation
        user = request.user
        allowed = bool(user and user.is_authenticated) and (
            user.is_reception_staff or reservation.is_owned_by(user)
        )
        token = request.query_params.get("token") or request.GET.get("token")
        if not allowed and token and payment.token_matches(token):
            allowed = True
        if not allowed:
            return HttpResponse(
                '{"detail": "Brak uprawnień do pobrania tego dokumentu."}',
                content_type="application/json",
                status=403,
            )
        content = build_payment_confirmation_pdf(payment)
        return _pdf_response(content, f"potwierdzenie-{payment.transaction_id}.pdf")


class RegistrationCardPDFView(APIView):
    """GET /api/reception/reservations/{id}/meldunek/ — karta meldunkowa PDF."""

    permission_classes = [IsReceptionStaff]

    def get(self, request, reservation_id: int):
        reservation = (
            Reservation.objects.select_related("client", "room", "room__category")
            .filter(pk=reservation_id)
            .first()
        )
        if reservation is None:
            return HttpResponse(
                '{"detail": "Nie znaleziono rezerwacji."}',
                content_type="application/json",
                status=404,
            )
        content = build_registration_card_pdf(reservation)
        return _pdf_response(content, f"karta-meldunkowa-{reservation.code}.pdf")
