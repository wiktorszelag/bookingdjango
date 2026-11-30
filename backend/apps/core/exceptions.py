"""Obsługa błędów DRF w formacie zrozumiałym dla frontendu.

Frontend odczytuje pole ``detail``; dodatkowo przekazujemy ``errors`` z
szczegółami walidacji poszczególnych pól, aby mogły być wyświetlone.
"""

from rest_framework.views import exception_handler

FIELD_LABELS = {
    "check_in": "Data zameldowania",
    "check_out": "Data wymeldowania",
    "guests": "Liczba gości",
    "room": "Pokój",
    "room_id": "Pokój",
    "client": "Klient",
    "status": "Status",
    "amount": "Kwota",
    "currency": "Waluta",
    "password": "Hasło",
    "email": "Adres e-mail",
    "login": "Login",
    "non_field_errors": "Nieprawidłowe dane",
}


def _first_message(data):
    """Wyciąga pierwszy komunikat błędu z dowolnie zagnieżdżonej struktury."""
    if isinstance(data, str):
        return data
    if isinstance(data, list) and data:
        return _first_message(data[0])
    if isinstance(data, dict):
        for key, value in data.items():
            message = _first_message(value)
            label = FIELD_LABELS.get(key)
            if label and message and label not in message:
                return f"{label}: {message}"
            if message:
                return message
    return None


def api_exception_handler(exc, context):
    response = exception_handler(exc, context)
    if response is None:
        return response

    data = response.data
    detail = None
    if isinstance(data, dict) and "detail" in data:
        detail = _first_message(data["detail"])
    if not detail:
        detail = _first_message(data)
    if not detail:
        detail = "Wystąpił błąd podczas przetwarzania żądania."

    if isinstance(data, dict) and "detail" not in data:
        response.data = {"detail": detail, "errors": data}
    elif isinstance(data, dict):
        response.data = {"detail": detail, "errors": data}
    else:
        response.data = {"detail": detail}

    # Komunikaty zależne od kodu odpowiedzi, aby były zrozumiałe po polsku.
    if response.status_code == 401 and detail in {"Authentication credentials were not provided.", "Given token not valid for any token type", "Token is invalid or expired"}:
        response.data["detail"] = "Wymagane jest zalogowanie (nieprawidłowy lub brak tokenu JWT)."
    if response.status_code == 403 and detail in {"You do not have permission to perform this action."}:
        response.data["detail"] = "Brak uprawnień do wykonania tej operacji."
    if response.status_code == 404:
        response.data["detail"] = "Nie znaleziono żądanego zasobu."
    return response
