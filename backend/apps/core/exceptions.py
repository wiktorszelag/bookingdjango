"""Spójny format błędów API: pole ``detail`` oraz szczegóły pól w ``errors``."""

from rest_framework.views import exception_handler


def _first_message(data):
    if isinstance(data, str):
        return data
    if isinstance(data, list) and data:
        return _first_message(data[0])
    if isinstance(data, dict):
        for value in data.values():
            message = _first_message(value)
            if message:
                return message
    return None


def api_exception_handler(exc, context):
    response = exception_handler(exc, context)
    if response is None:
        return response
    data = response.data
    if isinstance(data, dict) and "detail" in data:
        return response
    detail = _first_message(data) or "Wystąpił błąd podczas przetwarzania żądania."
    response.data = {"detail": detail, "errors": data}
    return response
