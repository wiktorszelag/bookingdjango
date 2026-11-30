"""Widoki raportów dostępnych wyłącznie dla Managera."""

from django.utils import timezone
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.permissions import IsManager
from apps.hotel.views import parse_date
from apps.reception.services import daily_traffic
from apps.reservations.serializers import ReservationSerializer
from apps.reservations.views import reservation_payload

from . import services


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
        return Response(services.monthly_revenue(month))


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
        return Response(services.occupancy_rate(day=day, start=start, end=end))


class RoomRankingReportView(APIView):
    """GET /api/reports/room-ranking/ — ranking popularności pokoi i standardów."""

    permission_classes = [IsManager]

    def get(self, request):
        return Response(services.room_ranking())


class CancellationsReportView(APIView):
    """GET /api/reports/cancellations/ — anulowania i nieudane transakcje."""

    permission_classes = [IsManager]

    def get(self, request):
        data = services.cancellations_report()
        reservations = data.pop("reservations")
        data["rows"] = serialize_reservations(reservations, request)
        return Response(data)
