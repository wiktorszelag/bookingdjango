"""Usługi panelu recepcji: dzienny ruch gości i rezerwacje walk-in."""

from datetime import date

from django.db import connection
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.payments.models import Payment
from apps.reservations.models import Reservation
from apps.reservations.services import create_reservation

MOVEMENT_VIEW = "v_dzisiejszy_ruch_gosci"
EXCLUDED_FOR_DAILY_VIEW = (Reservation.Status.ANULOWANA, Reservation.Status.ODRZUCONA)


def fetch_daily_traffic_view() -> list[dict]:
    """Odczytuje dzisiejszy ruch gości z widoku SQL ``v_dzisiejszy_ruch_gosci``.

    Zapytanie jest parametryzowane (brak konkatenacji SQL), a widok sam
    ogranicza dane do bieżącej daty serwera.
    """
    with connection.cursor() as cursor:
        cursor.execute(
            f"""
            SELECT rezerwacja_id, kod_rezerwacji, gosc, email, telefon,
                   numer_pokoju, nazwa_pokoju, kategoria,
                   data_zameldowania, data_wymeldowania, liczba_gosci,
                   status_rezerwacji, status_platnosci, metoda_platnosci,
                   kwota_calkowita, kierunek
            FROM {MOVEMENT_VIEW}
            ORDER BY kierunek, nazwa_pokoju
            """
        )
        columns = [column[0] for column in cursor.description]
        rows = [dict(zip(columns, row)) for row in cursor.fetchall()]

    for row in rows:
        for key in ("data_zameldowania", "data_wymeldowania"):
            if isinstance(row.get(key), date):
                row[key] = row[key].isoformat()
        if row.get("kwota_calkowita") is not None:
            row["kwota_calkowita"] = float(row["kwota_calkowita"])
    return rows


def daily_traffic(day: date | None = None) -> dict:
    """Dane dziennego ruchu gości (przyjazdy i wyjazdy) dla wskazanego dnia.

    Dla dnia bieżącego korzysta z widoku SQL wymaganego przez dokumentację,
    dla pozostałych dat - z zapytań ORM (widok jest z definicji "dzisiejszy").
    """
    day = day or timezone.localdate()
    is_today = day == timezone.localdate()

    view_rows: list[dict] = []
    if is_today:
        view_rows = fetch_daily_traffic_view()
        check_in_ids = [row["rezerwacja_id"] for row in view_rows if row["kierunek"] == "PRZYJAZD"]
        check_out_ids = [row["rezerwacja_id"] for row in view_rows if row["kierunek"] == "WYJAZD"]
        reservations = {
            reservation.id: reservation
            for reservation in Reservation.objects.select_related(
                "client", "room", "room__category"
            )
            .prefetch_related("payments")
            .filter(id__in=check_in_ids + check_out_ids)
        }
        check_ins = [reservations[pk] for pk in check_in_ids if pk in reservations]
        check_outs = [reservations[pk] for pk in check_out_ids if pk in reservations]
    else:
        base = (
            Reservation.objects.select_related("client", "room", "room__category")
            .prefetch_related("payments")
            .exclude(status__in=EXCLUDED_FOR_DAILY_VIEW)
        )
        check_ins = list(base.filter(check_in=day).order_by("room__number"))
        check_outs = list(base.filter(check_out=day).order_by("room__number"))

    return {
        "date": day.isoformat(),
        "check_ins": check_ins,
        "check_outs": check_outs,
        "ruchu": view_rows,
        "source": MOVEMENT_VIEW if is_today else "reservations",
        "counts": {"check_ins": len(check_ins), "check_outs": len(check_outs)},
    }


def create_walk_in(*, room, client, check_in: date, check_out: date, guests: int, notes: str, method: str, actor):
    """Rezerwacja bezpośrednia w recepcji - od razu zameldowana i opłacona."""
    today = timezone.localdate()
    if check_in != today:
        raise ValidationError(
            {
                "dataZameldowania": [
                    "Rezerwacja walk-in musi rozpoczynać się w dniu dzisiejszym. "
                    "Rezerwacje na przyszłe terminy należy utworzyć standardowo."
                ]
            }
        )
    allowed = [choice[0] for choice in Payment.Method.choices]
    if method not in allowed:
        raise ValidationError({"metodaPlatnosci": ["Nieznana metoda płatności."]})

    return create_reservation(
        room=room,
        client=client,
        check_in=check_in,
        check_out=check_out,
        guests=guests,
        notes=notes,
        method=method,
        source="RECEPCJA",
        status=Reservation.Status.ZAMELDOWANA,
        actor=actor,
    )
