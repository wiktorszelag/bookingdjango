"""Wspólne narzędzia: formatowanie kwot i parsowanie parametrów zapytań."""

from datetime import date
from decimal import Decimal, InvalidOperation

from rest_framework.exceptions import ValidationError


def money(value) -> int | float | None:
    """Zwraca kwotę jako liczbę JSON (int gdy całkowita, float w przeciwnym razie).

    Frontend wykonuje operacje arytmetyczne i ``toFixed(2)`` na kwotach, więc
    nie mogą być one serializowane jako łańcuchy znaków.
    """
    if value is None:
        return None
    if isinstance(value, str):
        try:
            value = Decimal(value)
        except (InvalidOperation, TypeError):
            return None
    decimal_value = Decimal(value).quantize(Decimal("0.01"))
    if decimal_value == decimal_value.to_integral_value():
        return int(decimal_value)
    return float(decimal_value)


def parse_date(value: str, field_name: str) -> date:
    """Parsuje datę RRRR-MM-DD z parametru zapytania."""
    try:
        return date.fromisoformat(str(value))
    except (TypeError, ValueError):
        raise ValidationError({field_name: ["Nieprawidłowy format daty (RRRR-MM-DD)."]})


def parse_bool(value, default: bool = False) -> bool:
    if value is None:
        return default
    return str(value).strip().lower() in {"1", "true", "yes", "tak", "on"}
