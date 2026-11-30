"""Widoki rezerwacji, recepcji, raportów i dokumentów."""

from django.conf import settings
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import NotFound, PermissionDenied
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.permissions import IsManager, IsReceptionStaff
from apps.core.utils import parse_date
from apps.payments.models import Payment
from apps.reservations.models import Reservation
from apps.reservations.serializers import (
    ReservationCreateSerializer,
    ReservationSerializer,
    ReservationUpdateSerializer,
    StatusUpdateSerializer,
)
from apps.reservations.services import (
    change_status,
    create_reservation,
    resolve_client,
    update_reservation,
)

from . import reports
from .documents import (
    build_payment_confirmation_pdf,
    build_registration_card_pdf,
    build_voucher_pdf,
)
from .reception import create_walk_in, daily_traffic


def reservation_payload(reservation: Reservation, request=None, *, include_token: bool = False):
    context = {
        "request": request,
        "include_payment_token": bool(include_token and settings.PAYMENT_SIMULATOR_ENABLED),
    }
    return ReservationSerializer(reservation, context=context).data


def payment_session_payload(payment) -> dict:
    return {
        "transaction_id": payment.transaction_id,
        "amount": float(payment.amount),
        "currency": payment.currency,
        "payment_method": payment.method,
        "status": payment.status,
        "redirect_url": f"{settings.FRONTEND_BASE_URL}/payment-gateway/{payment.transaction_id}",
        "expires_at": payment.reservation.expires_at,
        "payment_token": payment.session_token,
    }


class ReservationListCreateView(APIView):
    """GET /api/reservations/ (personel: wszystkie; klient: własne) oraz POST."""

    def get_permissions(self):
        if self.request.method == "POST":
            return [AllowAny()]
        return [IsAuthenticated()]

    def get(self, request):
        user = request.user
        queryset = Reservation.objects.select_related(
            "client", "room", "room__category"
        ).prefetch_related("payments")

        if not user.is_reception_staff:
            queryset = queryset.filter(client__user=user)

        status_param = request.query_params.get("status")
        if status_param:
            statuses = [item.strip() for item in status_param.split(",") if item.strip()]
            if statuses:
                queryset = queryset.filter(status__in=statuses)

        search = (request.query_params.get("q") or "").strip()
        if search:
            queryset = queryset.filter(
                Q(code__icontains=search)
                | Q(client__first_name__icontains=search)
                | Q(client__last_name__icontains=search)
                | Q(client__phone__icontains=search)
                | Q(client__email__icontains=search)
                | Q(room__name__icontains=search)
                | Q(room__number__icontains=search)
                | Q(room__category__name__icontains=search)
            )

        room_param = request.query_params.get("room")
        if room_param:
            try:
                queryset = queryset.filter(room_id=int(room_param))
            except (TypeError, ValueError):
                from rest_framework.exceptions import ValidationError

                raise ValidationError({"room": ["Nieprawidłowy identyfikator pokoju."]})

        date_param = request.query_params.get("date")
        if date_param:
            day = parse_date(date_param, "date")
            queryset = queryset.filter(Q(check_in=day) | Q(check_out=day))

        data = [
            reservation_payload(reservation, request)
            for reservation in queryset.order_by("-created_at", "-id")
        ]
        return Response(data)

    def post(self, request):
        serializer = ReservationCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        client = resolve_client(
            request.user if request.user.is_authenticated else None, data["klient"]
        )
        reservation = create_reservation(
            room=data["room"],
            client=client,
            check_in=data["dataZameldowania"],
            check_out=data["dataWymeldowania"],
            guests=data["liczbaGosci"],
            notes=data["uwagi"],
            method=data["metodaPlatnosci"],
            actor=request.user if request.user.is_authenticated else None,
        )
        payment = reservation.latest_payment()
        payload = reservation_payload(reservation, request, include_token=True)
        payload["payment_session"] = payment_session_payload(payment)
        return Response(payload, status=status.HTTP_201_CREATED)


class MyReservationsView(APIView):
    """GET /api/reservations/my/ — rezerwacje zalogowanego klienta."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        if request.user.is_reception_staff:
            queryset = Reservation.objects.filter(created_by=request.user)
        else:
            queryset = Reservation.objects.filter(client__user=request.user)
        queryset = queryset.select_related(
            "client", "room", "room__category"
        ).prefetch_related("payments").order_by("-created_at", "-id")
        return Response([reservation_payload(reservation, request) for reservation in queryset])


class ReservationDetailView(APIView):
    """GET (właściciel/personel) oraz PATCH (personel) rezerwacji."""

    def get_permissions(self):
        if self.request.method in {"PATCH", "PUT"}:
            return [IsReceptionStaff()]
        return [IsAuthenticated()]

    def _get_object(self, request, pk) -> Reservation:
        reservation = get_object_or_404(
            Reservation.objects.select_related("client", "room", "room__category").prefetch_related(
                "payments"
            ),
            pk=pk,
        )
        if not request.user.is_reception_staff and not reservation.is_owned_by(request.user):
            from rest_framework.exceptions import PermissionDenied

            raise PermissionDenied("Brak uprawnień do tej rezerwacji.")
        return reservation

    def get(self, request, pk):
        reservation = self._get_object(request, pk)
        return Response(reservation_payload(reservation, request))

    def put(self, request, pk):
        return self.patch(request, pk)

    def patch(self, request, pk):
        reservation = get_object_or_404(Reservation, pk=pk)
        serializer = ReservationUpdateSerializer(
            data=request.data, partial=True, context={"reservation": reservation}
        )
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        room = reservation.room
        if "roomId" in data:
            from apps.hotel.models import Room

            room = get_object_or_404(Room, pk=data["roomId"])
        client_data = data.get("klient")
        updated = update_reservation(
            reservation,
            room=room,
            check_in=data.get("dataZameldowania"),
            check_out=data.get("dataWymeldowania"),
            guests=data.get("liczbaGosci"),
            notes=data.get("uwagi"),
            client_data=client_data,
        )
        updated.refresh_from_db()
        return Response(reservation_payload(updated, request))


class ReservationStatusView(APIView):
    """PATCH /api/reservations/{id}/status/ — kontrolowana zmiana statusu."""

    permission_classes = [IsAuthenticated]

    def patch(self, request, pk):
        reservation = get_object_or_404(
            Reservation.objects.select_related("client", "room", "room__category"), pk=pk
        )
        user = request.user
        if not user.is_reception_staff and not reservation.is_owned_by(user):
            from rest_framework.exceptions import PermissionDenied

            raise PermissionDenied("Brak uprawnień do tej rezerwacji.")

        serializer = StatusUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        target = serializer.validated_data["status"]

        if not user.is_reception_staff and target != Reservation.Status.ANULOWANA:
            return Response(
                {
                    "detail": "Klient może wyłącznie anulować własną rezerwację. "
                    "Potwierdzenie płatności następuje przez bramkę płatniczą."
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        updated = change_status(reservation, target)
        updated.refresh_from_db()
        return Response(reservation_payload(updated, request))


# --- Panel recepcji ---------------------------------------------------------
class DailyTrafficView(APIView):
    """GET /api/reception/daily-traffic/?date=RRRR-MM-DD — dzienny ruch gości."""

    permission_classes = [IsReceptionStaff]

    def get(self, request):
        day_param = request.query_params.get("date")
        day = parse_date(day_param, "date") if day_param else timezone.localdate()
        data = daily_traffic(day)
        return Response(
            {
                "date": data["date"],
                "check_ins": [
                    reservation_payload(reservation, request)
                    for reservation in data["check_ins"]
                ],
                "check_outs": [
                    reservation_payload(reservation, request)
                    for reservation in data["check_outs"]
                ],
                "ruchu": data["ruchu"],
                "source": data["source"],
                "counts": data["counts"],
            }
        )


class WalkInView(APIView):
    """POST /api/reception/walk-in/ — rezerwacja bezpośrednia z recepcji."""

    permission_classes = [IsReceptionStaff]

    def post(self, request):
        serializer = ReservationCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        client = resolve_client(None, data["klient"])
        reservation = create_walk_in(
            room=data["room"],
            client=client,
            check_in=data["dataZameldowania"],
            check_out=data["dataWymeldowania"],
            guests=data["liczbaGosci"],
            notes=data["uwagi"],
            method=data["metodaPlatnosci"],
            actor=request.user,
        )
        payment = reservation.latest_payment()
        payload = reservation_payload(reservation, request)
        payload["payment_session"] = {
            "transaction_id": payment.transaction_id if payment else None,
            "status": payment.status if payment else None,
        }
        return Response(payload, status=status.HTTP_201_CREATED)


class CheckInView(APIView):
    """POST /api/reception/reservations/{id}/check-in/ — zameldowanie gościa."""

    permission_classes = [IsReceptionStaff]

    def post(self, request, reservation_id: int):
        reservation = get_object_or_404(Reservation, pk=reservation_id)
        reservation = change_status(
            reservation, Reservation.Status.ZAMELDOWANA
        )
        reservation.refresh_from_db()
        return Response(reservation_payload(reservation, request))


class CheckOutView(APIView):
    """POST /api/reception/reservations/{id}/check-out/ — wymeldowanie gościa."""

    permission_classes = [IsReceptionStaff]

    def post(self, request, reservation_id: int):
        reservation = get_object_or_404(Reservation, pk=reservation_id)
        reservation = change_status(
            reservation, Reservation.Status.ZREALIZOWANA
        )
        reservation.refresh_from_db()
        return Response(reservation_payload(reservation, request))


# --- Raporty ----------------------------------------------------------------
def serialize_reservations(reservations, request):
    return [reservation_payload(reservation, request) for reservation in reservations]


class DailyTrafficReportView(APIView):
    """GET /api/reports/daily-traffic/?date=RRRR-MM-DD — raport dziennego ruchu."""

    permission_classes = [IsManager]

    def get(self, request):
        day_param = request.query_params.get("date")
        day = parse_date(day_param, "date") if day_param else timezone.localdate()
        data = daily_traffic(day)
        return Response(
            {
                "date": data["date"],
                "check_ins": serialize_reservations(data["check_ins"], request),
                "check_outs": serialize_reservations(data["check_outs"], request),
                "ruchu": data["ruchu"],
                "source": data["source"],
                "counts": data["counts"],
            }
        )


class MonthlyRevenueReportView(APIView):
    """GET /api/reports/monthly-revenue/?month=RRRR-MM — miesięczny raport finansowy."""

    permission_classes = [IsManager]

    def get(self, request):
        month = request.query_params.get("month")
        return Response(reports.monthly_revenue(month))


class OccupancyRateReportView(APIView):
    """GET /api/reports/occupancy-rate/ — procentowe obłożenie obiektu."""

    permission_classes = [IsManager]

    def get(self, request):
        date_param = request.query_params.get("date")
        start_param = request.query_params.get("start_date")
        end_param = request.query_params.get("end_date")
        day = parse_date(date_param, "date") if date_param else timezone.localdate()
        start = parse_date(start_param, "start_date") if start_param else None
        end = parse_date(end_param, "end_date") if end_param else None
        return Response(reports.occupancy_rate(day=day, start=start, end=end))


class RoomRankingReportView(APIView):
    """GET /api/reports/room-ranking/ — ranking popularności pokoi i standardów."""

    permission_classes = [IsManager]

    def get(self, request):
        return Response(reports.room_ranking())


class CancellationsReportView(APIView):
    """GET /api/reports/cancellations/ — anulowania i nieudane transakcje."""

    permission_classes = [IsManager]

    def get(self, request):
        data = reports.cancellations_report()
        reservations = data.pop("reservations")
        data["rows"] = serialize_reservations(reservations, request)
        return Response(data)


# --- Dokumenty PDF ----------------------------------------------------------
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
    token = request.query_params.get("token")
    if token:
        return any(payment.token_matches(token) for payment in reservation.payments.all())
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
            raise NotFound("Nie znaleziono rezerwacji o podanym kodzie.")
        if not _may_access_reservation(request, reservation):
            raise PermissionDenied("Brak uprawnień do pobrania tego dokumentu.")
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
            raise NotFound("Nie znaleziono transakcji o podanym identyfikatorze.")
        reservation = payment.reservation
        user = request.user
        allowed = bool(user and user.is_authenticated) and (
            user.is_reception_staff or reservation.is_owned_by(user)
        )
        token = request.query_params.get("token")
        if not allowed and token and payment.token_matches(token):
            allowed = True
        if not allowed:
            raise PermissionDenied("Brak uprawnień do pobrania tego dokumentu.")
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
            raise NotFound("Nie znaleziono rezerwacji.")
        content = build_registration_card_pdf(reservation)
        return _pdf_response(content, f"karta-meldunkowa-{reservation.code}.pdf")
