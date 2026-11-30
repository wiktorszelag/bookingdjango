"""Serializatory płatności i webhooka bramki płatniczej."""

from decimal import Decimal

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
        "id": payment.id,
        "idTransakcji": payment.transaction_id,
        "kwota": money(payment.amount),
        "waluta": payment.currency,
        "metodaPlatnosci": payment.method,
        "status": payment.status,
        "dataKsiegowania": _iso(payment.paid_at),
        "utworzono": _iso(payment.created_at),
    }
    if include_token:
        data["tokenPlatnosci"] = payment.session_token
    return data


class WebhookPayloadSerializer(serializers.Serializer):
    """Ładunek webhooka bramki płatniczej (JSON)."""

    transaction_id = serializers.CharField(max_length=64)
    reservation_code = serializers.CharField(max_length=64, required=False, allow_blank=True)
    amount = serializers.DecimalField(max_digits=10, decimal_places=2)
    currency = serializers.CharField(max_length=3, required=False, default="PLN")
    payment_method = serializers.CharField(max_length=32, required=False, allow_blank=True)
    status = serializers.ChoiceField(choices=["COMPLETED", "FAILED", "REFUNDED"])
    event_id = serializers.CharField(max_length=64, required=False, allow_blank=True)
    provider = serializers.CharField(max_length=32, required=False, allow_blank=True)

    def validate_currency(self, value: str) -> str:
        return (value or "PLN").upper()

    def validate_amount(self, value: Decimal) -> Decimal:
        if value <= 0:
            raise serializers.ValidationError("Kwota transakcji musi być większa od zera.")
        return value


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
