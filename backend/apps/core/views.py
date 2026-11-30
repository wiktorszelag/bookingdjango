"""Widoki pomocnicze (health-check)."""

from django.db import connection
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView


class HealthView(APIView):
    """GET /api/health/ — sprawdzenie dostępności API i bazy danych."""

    permission_classes = [AllowAny]

    def get(self, request):
        database_ok = True
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                cursor.fetchone()
        except Exception:  # noqa: BLE001 - raport stanu, nie błąd aplikacji
            database_ok = False
        return Response(
            {
                "status": "ok" if database_ok else "degraded",
                "database": "postgresql" if database_ok else "unavailable",
            },
            status=200 if database_ok else 503,
        )
