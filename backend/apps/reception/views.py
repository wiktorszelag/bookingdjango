"""Widoki panelu recepcji: dzienny ruch, walk-in, check-in/check-out."""

from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.permissions import IsReceptionStaff
from apps.hotel.views import parse_date
from apps.reservations.models import Reservation
from apps.reservations.serializers import ReservationCreateSerializer
from apps.reservations.services import change_status, resolve_client
from apps.reservations.views import reservation_payload

from .services import create_walk_in, daily_traffic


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
        client = resolve_client(None, data["client"])
        reservation = create_walk_in(
            room=data["room"],
            client=client,
            check_in=data["check_in"],
            check_out=data["check_out"],
            guests=data["guests"],
            notes=data["notes"],
            method=data["method"],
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
            reservation, Reservation.Status.ZAMELDOWANA, actor=request.user
        )
        reservation.refresh_from_db()
        return Response(reservation_payload(reservation, request))


class CheckOutView(APIView):
    """POST /api/reception/reservations/{id}/check-out/ — wymeldowanie gościa."""

    permission_classes = [IsReceptionStaff]

    def post(self, request, reservation_id: int):
        reservation = get_object_or_404(Reservation, pk=reservation_id)
        reservation = change_status(
            reservation, Reservation.Status.ZREALIZOWANA, actor=request.user
        )
        reservation.refresh_from_db()
        return Response(reservation_payload(reservation, request))
