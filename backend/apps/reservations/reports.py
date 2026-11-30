"""Raporty i analityka oparte na rzeczywistych danych z PostgreSQL.

Wszystkie wartoĂ„Ä…Ă˘â‚¬Ĺźci liczone sÄ‚â€žĂ˘â‚¬Â¦ zapytaniami ORM/SQL (COUNT, SUM, AVG, GROUP BY),
bez Ă„Ä…Ă„Ëťadnych danych atrap ani zaszytych na staĂ„Ä…Ă˘â‚¬Ĺˇe statystyk.
"""

from datetime import date, datetime, time, timedelta
from decimal import Decimal

from django.db import connection
from django.db.models import Count, IntegerField, Q, Sum
from django.db.models.expressions import RawSQL
from django.utils import timezone

from apps.core.utils import money
from apps.hotel.models import Room
from apps.payments.models import Payment

from .models import Reservation
from .services import active_blocking_filter

NON_REVENUE_STATUSES = (Reservation.Status.ANULOWANA, Reservation.Status.ODRZUCONA)
POPULARITY_EXCLUDED = (Reservation.Status.ANULOWANA, Reservation.Status.ODRZUCONA)
REVENUE_PAYMENT_STATUSES = (Payment.Status.COMPLETED, Payment.Status.REFUNDED)


def _aware_start(day: date) -> datetime:
    return timezone.make_aware(datetime.combine(day, time.min), timezone.get_current_timezone())


def parse_month(value: str | None) -> tuple[date, date]:
    """Zwraca poczÄ‚â€žĂ˘â‚¬Â¦tek i koniec (wyĂ„Ä…Ă˘â‚¬ĹˇÄ‚â€žĂ˘â‚¬Â¦czny) miesiÄ‚â€žĂ˘â‚¬Â¦ca w formacie YYYY-MM."""
    today = timezone.localdate()
    if not value:
        start = today.replace(day=1)
    else:
        try:
            parsed = datetime.strptime(str(value), "%Y-%m")
            start = parsed.date().replace(day=1)
        except ValueError:
            from rest_framework.exceptions import ValidationError

            raise ValidationError({"month": ["NieprawidĂ„Ä…Ă˘â‚¬Ĺˇowy format miesiÄ‚â€žĂ˘â‚¬Â¦ca (oczekiwano RRRR-MM)."]})
    if start.month == 12:
        end = date(start.year + 1, 1, 1)
    else:
        end = date(start.year, start.month + 1, 1)
    return start, end


def month_view_row(month_start: date) -> dict | None:
    """Odczyt wiersza widoku ``v_miesieczne_przychody_i_oblozenie``."""
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT rok, miesiac, przychody, zwroty, przychod_netto, liczba_platnosci,
                   zajete_doby, dostepne_doby, oblozenie_procent
            FROM v_miesieczne_przychody_i_oblozenie
            WHERE rok = %s AND miesiac = %s
            """,
            [month_start.year, month_start.month],
        )
        row = cursor.fetchone()
        if row is None:
            return None
        columns = [column[0] for column in cursor.description]
    data = dict(zip(columns, row))
    for key in ("przychody", "zwroty", "przychod_netto", "oblozenie_procent"):
        if data.get(key) is not None:
            data[key] = float(data[key])
    return data


def active_rooms_count() -> int:
    return Room.objects.filter(is_active=True).count()


def occupied_rooms_on(day: date) -> int:
    """Liczba pokoi zajÄ‚â€žĂ˘â€žËtych w danym dniu (przedziaĂ„Ä…Ă˘â‚¬Ĺˇ pĂ„â€šÄąâ€šĂ„Ä…Ă˘â‚¬Ĺˇotwarty)."""
    return (
        Reservation.objects.filter(
            check_in__lte=day, check_out__gt=day
        )
        .filter(active_blocking_filter())
        .values("room_id")
        .distinct()
        .count()
    )


def period_room_nights(start: date, end: date) -> tuple[int, int]:
    """Zwraca (zajÄ‚â€žĂ˘â€žËte osobodoby, zajÄ‚â€žĂ˘â€žËte doby pokojowe) w przedziale [start, end)."""
    days = (end - start).days
    if days <= 0:
        return 0, 0
    reservations = (
        Reservation.objects.filter(check_in__lt=end, check_out__gt=start)
        .filter(active_blocking_filter())
        .values("check_in", "check_out", "guests")
    )
    occupied_nights = 0
    guest_nights = 0
    for reservation in reservations.iterator():
        overlap_start = max(reservation["check_in"], start)
        overlap_end = min(reservation["check_out"], end)
        nights = (overlap_end - overlap_start).days
        if nights > 0:
            occupied_nights += nights
            guest_nights += nights * reservation["guests"]
    return guest_nights, occupied_nights


def occupancy_rate(day: date | None = None, start: date | None = None, end: date | None = None) -> dict:
    """Raport obĂ„Ä…Ă˘â‚¬ĹˇoĂ„Ä…Ă„Ëťenia obiektu.

    * ``occupancy_rate`` - procent pokoi zajÄ‚â€žĂ˘â€žËtych w wybranym dniu (zgodny z UI),
    * ``occupancy_rate_period`` - procent wykorzystania dostÄ‚â€žĂ˘â€žËpnych pokojodĂ„â€šÄąâ€šb
      w przedziale [start, end) liczony jako zajÄ‚â€žĂ˘â€žËte_doby / (aktywne_pokoje * dni).
    """
    day = day or timezone.localdate()
    if start and end and end <= start:
        from rest_framework.exceptions import ValidationError

        raise ValidationError({"end_date": ["Data koĂ„Ä…Ă˘â‚¬Ĺľcowa musi byÄ‚â€žĂ˘â‚¬Ë‡ pĂ„â€šÄąâ€šĂ„Ä…ÄąĹşniejsza niĂ„Ä…Ă„Ëť poczÄ‚â€žĂ˘â‚¬Â¦tkowa."]})
    start = start or day.replace(day=1)
    if end is None:
        end = date(start.year + 1, 1, 1) if start.month == 12 else date(start.year, start.month + 1, 1)
    days = max(0, (end - start).days)

    active = active_rooms_count()
    occupied_today = occupied_rooms_on(day)
    rate = round(occupied_today / active * 100, 1) if active else 0.0

    guest_nights, occupied_nights = period_room_nights(start, end)
    available_room_nights = active * days
    rate_period = (
        round(occupied_nights / available_room_nights * 100, 1)
        if available_room_nights
        else 0.0
    )

    all_time_guest_nights = 0
    for reservation in (
        Reservation.objects.exclude(status__in=NON_REVENUE_STATUSES)
        .values("check_in", "check_out", "guests")
        .iterator()
    ):
        nights = max(0, (reservation["check_out"] - reservation["check_in"]).days)
        all_time_guest_nights += nights * reservation["guests"]

    return {
        "date": day.isoformat(),
        "period": {"start": start.isoformat(), "end": end.isoformat(), "days": days},
        "active_rooms_count": active,
        "occupied_rooms_today": occupied_today,
        "free_rooms_today": max(0, active - occupied_today),
        "occupancy_rate": int(round(rate)),
        "occupancy_rate_exact": rate,
        "occupied_room_nights": occupied_nights,
        "available_room_nights": available_room_nights,
        "occupancy_rate_period": rate_period,
        "total_guest_nights": all_time_guest_nights,
        "guest_nights_period": guest_nights,
        "chart_data": [
            {"name": "ZajÄ‚â€žĂ˘â€žËte", "value": occupied_today},
            {"name": "Wolne", "value": max(0, active - occupied_today)},
        ],
    }


def monthly_revenue(month: str | None = None) -> dict:
    """MiesiÄ‚â€žĂ˘â€žËczny raport finansowy: wpĂ„Ä…Ă˘â‚¬Ĺˇaty, zwroty, przychĂ„â€šÄąâ€šd netto i podziaĂ„Ä…Ă˘â‚¬Ĺˇ metod."""
    start, end = parse_month(month)
    start_dt = _aware_start(start)
    end_dt = _aware_start(end)

    gross_payments = Payment.objects.filter(
        paid_at__gte=start_dt, paid_at__lt=end_dt, status__in=REVENUE_PAYMENT_STATUSES
    )
    gross = gross_payments.aggregate(total=Sum("amount"))["total"] or Decimal("0.00")

    refunds_qs = Payment.objects.filter(
        refunded_at__gte=start_dt, refunded_at__lt=end_dt, status=Payment.Status.REFUNDED
    )
    refunds = refunds_qs.aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
    net = gross - refunds

    method_gross = {
        row["method"]: row["total"] or Decimal("0.00")
        for row in gross_payments.values("method").annotate(total=Sum("amount"))
    }
    method_refunds = {
        row["method"]: row["total"] or Decimal("0.00")
        for row in refunds_qs.values("method").annotate(total=Sum("amount"))
    }
    by_method = []
    for method in sorted(set(method_gross) | set(method_refunds)):
        value = method_gross.get(method, Decimal("0.00")) - method_refunds.get(method, Decimal("0.00"))
        by_method.append({"name": method or "Inna", "value": money(value)})
    by_method.sort(key=lambda item: item["value"] or 0, reverse=True)

    category_gross = {
        (row["reservation__room__category__name"] or "Standard"): row["total"] or Decimal("0.00")
        for row in gross_payments.values("reservation__room__category__name").annotate(
            total=Sum("amount")
        )
    }
    category_refunds = {
        (row["reservation__room__category__name"] or "Standard"): row["total"] or Decimal("0.00")
        for row in refunds_qs.values("reservation__room__category__name").annotate(
            total=Sum("amount")
        )
    }
    by_category = []
    for name in sorted(set(category_gross) | set(category_refunds)):
        value = category_gross.get(name, Decimal("0.00")) - category_refunds.get(name, Decimal("0.00"))
        by_category.append({"name": name, "value": money(value)})
    by_category.sort(key=lambda item: item["value"] or 0, reverse=True)

    paid_reservations = gross_payments.values("reservation_id").distinct().count()
    avg_transaction = (
        round(float(gross) / paid_reservations, 2) if paid_reservations else 0.0
    )

    view_row = month_view_row(start)
    return {
        "month": start.strftime("%Y-%m"),
        "date_from": start.isoformat(),
        "date_to": (end - timedelta(days=1)).isoformat(),
        "gross_revenue": money(gross),
        "refunds": money(refunds),
        "net_revenue": money(net),
        "total_revenue": money(net),
        "payments_count": gross_payments.count(),
        "completed_count": paid_reservations,
        "avg_transaction": avg_transaction,
        "by_method": by_method,
        "by_category": by_category,
        "occupancy": view_row,
    }


def room_ranking() -> dict:
    """Ranking popularnoĂ„Ä…Ă˘â‚¬Ĺźci pokoi i standardĂ„â€šÄąâ€šw (COUNT, SUM, AVG, GROUP BY)."""
    reservations = Reservation.objects.exclude(status__in=POPULARITY_EXCLUDED)
    stats = (
        reservations.values("room_id")
        .annotate(
            count=Count("id"),
            nights=Sum(RawSQL("(check_out_date - check_in_date)", [], output_field=IntegerField())),
            earnings=Sum("total_price"),
        )
    )
    by_room = {row["room_id"]: row for row in stats}

    category_stats = (
        reservations.values("room__category_id", "room__category__name")
        .annotate(
            count=Count("id"),
            nights=Sum(RawSQL("(check_out_date - check_in_date)", [], output_field=IntegerField())),
            earnings=Sum("total_price"),
        )
    )

    rows = []
    for room in Room.objects.select_related("category").order_by("number"):
        stat = by_room.get(room.id)
        count = stat["count"] if stat else 0
        nights = int(stat["nights"] or 0) if stat else 0
        earnings = stat["earnings"] or Decimal("0.00") if stat else Decimal("0.00")
        rows.append(
            {
                "id": room.id,
                "numerPokoju": room.number,
                "nazwa": room.name,
                "kategoria": room.category.name,
                "cenaZaDobe": money(room.price_per_night),
                "reservationCount": count,
                "totalNights": nights,
                "avgStay": f"{nights / count:.1f}" if count else "0.0",
                "totalEarnings": money(earnings),
                "czyAktywny": room.is_active,
            }
        )
    rows.sort(key=lambda item: (item["totalEarnings"] or 0, item["reservationCount"]), reverse=True)

    categories = [
        {
            "id": row["room__category_id"],
            "name": row["room__category__name"],
            "reservationCount": row["count"],
            "totalNights": int(row["nights"] or 0),
            "totalEarnings": money(row["earnings"] or Decimal("0.00")),
            "avgStay": f"{int(row['nights'] or 0) / row['count']:.1f}" if row["count"] else "0.0",
        }
        for row in category_stats
    ]
    categories.sort(key=lambda item: item["totalEarnings"] or 0, reverse=True)

    return {"rooms": rows, "categories": categories}


def cancellations_report() -> dict:
    """Anulowane rezerwacje, nieopĂ„Ä…Ă˘â‚¬Ĺˇacone w terminie i nieudane transakcje."""
    cancelled_qs = Reservation.objects.filter(
        Q(status__in=[Reservation.Status.ANULOWANA, Reservation.Status.ODRZUCONA])
        | Q(payments__status=Payment.Status.FAILED)
    ).distinct()
    potential = cancelled_qs.aggregate(total=Sum("total_price"))["total"] or Decimal("0.00")
    refunds = Payment.objects.filter(status=Payment.Status.REFUNDED).aggregate(
        total=Sum("amount")
    )["total"] or Decimal("0.00")
    failed_transactions = Payment.objects.filter(status=Payment.Status.FAILED).count()
    expired = (
        cancelled_qs.filter(status=Reservation.Status.ODRZUCONA)
        .filter(expires_at__isnull=False, expires_at__lt=timezone.now())
        .count()
    )
    return {
        "count": cancelled_qs.count(),
        "lost_revenue": money(potential),
        "refunded_amount": money(refunds),
        "net_loss": money(potential - refunds),
        "failed_transactions": failed_transactions,
        "expired_reservations": expired,
        "reservations": list(
            cancelled_qs.select_related("client", "room", "room__category")
            .prefetch_related("payments")
            .order_by("-created_at")
        ),
    }



