"""Wspólne narzędzia backendu: uprawnienia, wyjątki, walidacja kwot."""

from decimal import Decimal, InvalidOperation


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


def parse_decimal(value) -> Decimal:
    """Bezpiecznie konwertuje wartość wejściową na Decimal."""
    try:
        return Decimal(str(value)).quantize(Decimal("0.01"))
    except (InvalidOperation, TypeError, ValueError):
        raise ValueError("Nieprawidłowa wartość liczbowa.")
