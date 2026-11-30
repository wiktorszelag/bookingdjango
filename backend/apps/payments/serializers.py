"""Serializatory płatności."""

from rest_framework import serializers

from apps.core.utils import money

from .models import Payment


def _iso(value):
    if not value:
        return None
    return value.isoformat(timespec="seconds").replace("+00:00", "Z")


def payment_payload(payment: Payment, *, include_token: bool = False) -> dict:
    """Reprezentacja płatności w formacie oczekiwanym przez frontend."""
    data = {
        "idTransakcji": payment.transaction_id,
        "kwota": money(payment.amount),
        "waluta": payment.currency,
        "metodaPlatnosci": payment.method,
        "status": payment.status,
        "dataKsiegowania": _iso(payment.paid_at),
    }
    if include_token:
        data["tokenPlatnosci"] = payment.session_token
    return data


class SimulatePaymentSerializer(serializers.Serializer):
    """Parametry symulacji płatności (tylko tryb demonstracyjny)."""

    transaction_id = serializers.CharField(max_length=64)
    status = serializers.ChoiceField(choices=["COMPLETED", "FAILED"])
    payment_method = serializers.CharField(max_length=32, required=False, allow_blank=True)
    session_token = serializers.CharField(
        max_length=128, required=False, allow_blank=True, write_only=True
    )


class CreateSessionSerializer(serializers.Serializer):
    reservation_id = serializers.IntegerField(min_value=1)
    payment_method = serializers.CharField(
        max_length=32, required=False, allow_blank=True
    )
