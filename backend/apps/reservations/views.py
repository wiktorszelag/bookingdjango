"""Widoki rezerwacji: tworzenie, przeglądanie, edycja, anulowanie i statusy."""

from django.conf import settings
from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.permissions import IsReceptionStaff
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
            from apps.hotel.views import parse_date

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

        client = resolve_client(request.user if request.user.is_authenticated else None, data["client"])
        reservation = create_reservation(
            room=data["room"],
            client=client,
            check_in=data["check_in"],
            check_out=data["check_out"],
            guests=data["guests"],
            notes=data["notes"],
            method=data["method"],
            source="ONLINE",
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
            actor=request.user,
        )
        # Status (jeśli przekazany) zmieniamy wyłącznie przez wyspecjalizowaną akcję.
        new_status = data.get("status")
        if new_status and new_status != updated.status:
            updated = change_status(updated, new_status, actor=request.user)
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

        updated = change_status(
            reservation,
            target,
            actor=user,
            reason=serializer.validated_data.get("reason", ""),
        )
        updated.refresh_from_db()
        return Response(reservation_payload(updated, request))


class ReservationCancelView(APIView):
    """POST /api/reservations/{id}/cancel/ — anulowanie rezerwacji."""

    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        reservation = get_object_or_404(Reservation, pk=pk)
        user = request.user
        if not user.is_reception_staff and not reservation.is_owned_by(user):
            from rest_framework.exceptions import PermissionDenied

            raise PermissionDenied("Brak uprawnień do tej rezerwacji.")
        updated = change_status(
            reservation,
            Reservation.Status.ANULOWANA,
            actor=user,
            reason=str(request.data.get("reason", "")),
        )
        updated.refresh_from_db()
        return Response(reservation_payload(updated, request))
