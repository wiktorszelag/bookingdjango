"""Widoki płatności: webhook HMAC, symulator bramki, sesje i rejestr transakcji."""

from django.conf import settings
from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.permissions import IsReceptionStaff
from apps.reservations.models import Reservation
from apps.reservations.views import payment_session_payload, reservation_payload

from .models import Payment
from .serializers import (
    CreateSessionSerializer,
    SimulatePaymentSerializer,
    payment_payload,
)
from .services import (
    create_payment_session,
    process_signed_webhook,
    simulate_payment,
)


class PaymentWebhookView(APIView):
    """POST /api/payments/webhook/ — podpisany webhook operatora płatności.

    Podpis HMAC-SHA256 (nagłówek ``X-Payment-Signature``) weryfikowany jest na
    surowym ciele żądania. Webhook jest idempotentny.
    """

    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        signature = request.headers.get("X-Payment-Signature")
        result = process_signed_webhook(request.body, signature)
        payment = result["payment"]
        payment.refresh_from_db()
        reservation = Reservation.objects.select_related(
            "client", "room", "room__category"
        ).prefetch_related("payments").get(pk=payment.reservation_id)
        return Response(
            {
                "processed": True,
                "already_processed": result["already_processed"],
                "transaction_id": payment.transaction_id,
                "payment_status": payment.status,
                "reservation_status": reservation.status,
                "payment": payment_payload(payment),
                "reservation": reservation_payload(reservation, request),
            }
        )


class SimulatePaymentView(APIView):
    """POST /api/payments/simulate/ — symulacja zdarzenia bramki (tryb demo).

    Zdarzenie budowane i podpisywane jest po stronie serwera tym samym
    sekretem HMAC co webhook. Endpoint działa wyłącznie gdy
    ``PAYMENT_SIMULATOR_ENABLED`` jest włączone.
    """

    permission_classes = [AllowAny]

    def post(self, request):
        if not settings.PAYMENT_SIMULATOR_ENABLED:
            return Response(
                {
                    "detail": "Symulator płatności jest wyłączony. Wymagana jest integracja "
                    "z rzeczywistym operatorem płatności."
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        serializer = SimulatePaymentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        payment = (
            Payment.objects.select_related("reservation", "reservation__client")
            .filter(transaction_id=data["transaction_id"])
            .first()
        )
        if payment is None:
            return Response(
                {"detail": "Nie znaleziono sesji płatniczej o podanym identyfikatorze."},
                status=status.HTTP_404_NOT_FOUND,
            )

        user = request.user if request.user.is_authenticated else None
        allowed = False
        if user is not None and (user.is_reception_staff or payment.reservation.is_owned_by(user)):
            allowed = True
        if not allowed and payment.token_matches(data.get("session_token")):
            allowed = True
        if not allowed:
            return Response(
                {"detail": "Brak uprawnień do operacji na tej sesji płatniczej."},
                status=status.HTTP_403_FORBIDDEN,
            )

        result = simulate_payment(
            payment,
            status=data["status"],
            method=data.get("payment_method") or None,
            actor=user,
        )
        payment = result["payment"]
        payment.refresh_from_db()
        reservation = Reservation.objects.select_related(
            "client", "room", "room__category"
        ).prefetch_related("payments").get(pk=payment.reservation_id)
        return Response(
            {
                "processed": True,
                "already_processed": result["already_processed"],
                "transaction_id": payment.transaction_id,
                "payment_status": payment.status,
                "reservation_status": reservation.status,
                "payment": payment_payload(payment, include_token=True),
                "reservation": reservation_payload(reservation, request, include_token=True),
            }
        )


class CreatePaymentSessionView(APIView):
    """POST /api/payments/create-session/ — nowa sesja płatności dla rezerwacji."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = CreateSessionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        reservation = get_object_or_404(
            Reservation, pk=serializer.validated_data["reservation_id"]
        )
        user = request.user
        if not user.is_reception_staff and not reservation.is_owned_by(user):
            return Response(
                {"detail": "Brak uprawnień do tej rezerwacji."},
                status=status.HTTP_403_FORBIDDEN,
            )
        payment = create_payment_session(
            reservation, serializer.validated_data.get("payment_method") or None
        )
        return Response(
            {
                "payment": payment_payload(payment, include_token=True),
                "payment_session": payment_session_payload(payment),
                "reservation": reservation_payload(reservation, request),
            },
            status=status.HTTP_201_CREATED,
        )


class PaymentListView(APIView):
    """GET /api/payments/ — rejestr transakcji (Recepcja/Manager)."""

    permission_classes = [IsReceptionStaff]

    def get(self, request):
        queryset = Payment.objects.select_related(
            "reservation", "reservation__client"
        ).order_by("-created_at", "-id")

        status_param = request.query_params.get("status")
        if status_param:
            statuses = [item.strip().upper() for item in status_param.split(",") if item.strip()]
            if statuses:
                queryset = queryset.filter(status__in=statuses)

        method_param = request.query_params.get("method")
        if method_param:
            queryset = queryset.filter(method__iexact=method_param.strip())

        search = (request.query_params.get("q") or "").strip()
        if search:
            queryset = queryset.filter(
                Q(transaction_id__icontains=search)
                | Q(reservation__code__icontains=search)
                | Q(reservation__client__last_name__icontains=search)
            )

        data = []
        for payment in queryset:
            item = payment_payload(payment)
            item.update(
                {
                    "numerPotwierdzenia": payment.reservation.confirmation_number,
                    "reservationId": payment.reservation_id,
                    "klient": {
                        "imie": payment.reservation.client.first_name,
                        "nazwisko": payment.reservation.client.last_name,
                    },
                }
            )
            data.append(item)
        return Response(data)


class OnSitePaymentView(APIView):
    """POST /api/reception/reservations/{id}/onsite-payment/ — płatność na miejscu."""

    permission_classes = [IsReceptionStaff]

    def post(self, request, reservation_id: int):
        from django.db import transaction
        from django.utils import timezone

        from .services import generate_transaction_id

        method = str(request.data.get("method") or request.data.get("metodaPlatnosci") or "").strip()
        allowed = [choice[0] for choice in Payment.Method.choices]
        if method not in allowed:
            return Response(
                {
                    "detail": "Nieznana metoda płatności.",
                    "errors": {"metodaPlatnosci": ["Dozwolone: " + ", ".join(allowed)]},
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        with transaction.atomic():
            reservation = (
                Reservation.objects.select_for_update()
                .select_related("client", "room", "room__category")
                .prefetch_related("payments")
                .filter(pk=reservation_id)
                .first()
            )
            if reservation is None:
                return Response(
                    {"detail": "Nie znaleziono rezerwacji."},
                    status=status.HTTP_404_NOT_FOUND,
                )
            if reservation.status in Reservation.TERMINAL_STATUSES:
                return Response(
                    {"detail": "Nie można zarejestrować płatności dla zakończonej rezerwacji."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if reservation.is_paid:
                return Response(
                    {"detail": "Rezerwacja jest już opłacona."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            payment = Payment.objects.create(
                transaction_id=generate_transaction_id("PAY-REC"),
                reservation=reservation,
                amount=reservation.total_price,
                currency=settings.PAYMENT_CURRENCY,
                method=method,
                status=Payment.Status.COMPLETED,
                paid_at=timezone.now(),
                provider="recepcja",
                session_token=Payment.generate_session_token(),
            )
            reservation.status = Reservation.Status.POTWIERDZONA_OPLACONA
            reservation.save(update_fields=["status", "updated_at"])

        reservation.refresh_from_db()
        payload = reservation_payload(reservation, request)
        payload["payment"] = payment_payload(payment)
        return Response(payload, status=status.HTTP_201_CREATED)
