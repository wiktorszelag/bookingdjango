"""Widoki SQL wymagane przez dokumentację projektową.

* ``v_dzisiejszy_ruch_gosci`` - przyjazdy i wyjazdy gości w dniu bieżącym,
* ``v_miesieczne_przychody_i_oblozenie`` - miesięczne przychody, zwroty
  i obłożenie obiektu (ostatnie 12 miesięcy).

Widoki są odtwarzane w migracji, więc każda instalacja bazy jest powtarzalna.
"""

from django.db import migrations

CREATE_DZIENNY_RUCH = """
CREATE OR REPLACE VIEW v_dzisiejszy_ruch_gosci AS
SELECT
    r.id AS rezerwacja_id,
    r.code AS kod_rezerwacji,
    (c.first_name || ' ' || c.last_name) AS gosc,
    c.email AS email,
    c.phone AS telefon,
    rm.number AS numer_pokoju,
    rm.name AS nazwa_pokoju,
    cat.name AS kategoria,
    r.check_in AS data_zameldowania,
    r.check_out AS data_wymeldowania,
    r.guests AS liczba_gosci,
    r.status AS status_rezerwacji,
    latest.status AS status_platnosci,
    latest.method AS metoda_platnosci,
    r.total_price AS kwota_calkowita,
    CASE WHEN r.check_in = CURRENT_DATE THEN 'PRZYJAZD' ELSE 'WYJAZD' END AS kierunek
FROM reservations r
JOIN clients c ON c.id = r.client_id
JOIN rooms rm ON rm.id = r.room_id
JOIN room_categories cat ON cat.id = rm.category_id
LEFT JOIN LATERAL (
    SELECT p.status, p.method
    FROM payments p
    WHERE p.reservation_id = r.id
    ORDER BY p.created_at DESC, p.id DESC
    LIMIT 1
) latest ON TRUE
WHERE (r.check_in = CURRENT_DATE OR r.check_out = CURRENT_DATE)
  AND r.status NOT IN ('ANULOWANA', 'ODRZUCONA');
"""

CREATE_MIESIECZNE_PRZYCHODY = """
CREATE OR REPLACE VIEW v_miesieczne_przychody_i_oblozenie AS
WITH months AS (
    SELECT generate_series(
        date_trunc('month', CURRENT_DATE) - interval '11 months',
        date_trunc('month', CURRENT_DATE),
        interval '1 month'
    )::date AS miesiac
),
room_base AS (
    SELECT COUNT(*)::numeric AS liczba_pokoi
    FROM rooms
    WHERE is_active
),
revenue AS (
    SELECT
        date_trunc('month', p.paid_at)::date AS miesiac,
        SUM(CASE WHEN p.status IN ('COMPLETED', 'REFUNDED') THEN p.amount ELSE 0 END) AS przychody,
        SUM(CASE WHEN p.status = 'REFUNDED' THEN p.amount ELSE 0 END) AS zwroty,
        COUNT(*) FILTER (WHERE p.status IN ('COMPLETED', 'REFUNDED')) AS liczba_platnosci
    FROM payments p
    WHERE p.paid_at IS NOT NULL
    GROUP BY 1
),
occupancy AS (
    SELECT
        m.miesiac,
        COALESCE(
            SUM(
                GREATEST(
                    0,
                    LEAST(r.check_out, (m.miesiac + interval '1 month')::date)
                    - GREATEST(r.check_in, m.miesiac)
                )
            ),
            0
        ) AS zajete_doby
    FROM months m
    LEFT JOIN reservations r
        ON r.check_in < (m.miesiac + interval '1 month')::date
        AND r.check_out > m.miesiac
        AND r.status IN ('NOWA', 'OCZEKUJE_NA_PLATNOSC', 'POTWIERDZONA_OPLACONA', 'ZAMELDOWANA')
        AND NOT (
            r.status = 'OCZEKUJE_NA_PLATNOSC'
            AND r.expires_at IS NOT NULL
            AND r.expires_at < now()
        )
    GROUP BY m.miesiac
)
SELECT
    EXTRACT(YEAR FROM m.miesiac)::int AS rok,
    EXTRACT(MONTH FROM m.miesiac)::int AS miesiac,
    COALESCE(rev.przychody, 0) AS przychody,
    COALESCE(rev.zwroty, 0) AS zwroty,
    COALESCE(rev.przychody, 0) - COALESCE(rev.zwroty, 0) AS przychod_netto,
    COALESCE(rev.liczba_platnosci, 0) AS liczba_platnosci,
    occ.zajete_doby AS zajete_doby,
    (
        (SELECT liczba_pokoi FROM room_base)
        * EXTRACT(DAY FROM (m.miesiac + interval '1 month' - interval '1 day'))::int
    ) AS dostepne_doby,
    CASE
        WHEN (
            (SELECT liczba_pokoi FROM room_base)
            * EXTRACT(DAY FROM (m.miesiac + interval '1 month' - interval '1 day'))::int
        ) > 0
        THEN ROUND(
            occ.zajete_doby::numeric * 100.0
            / (
                (SELECT liczba_pokoi FROM room_base)
                * EXTRACT(DAY FROM (m.miesiac + interval '1 month' - interval '1 day'))::int
            ),
            1
        )
        ELSE 0
    END AS oblozenie_procent
FROM months m
LEFT JOIN revenue rev ON rev.miesiac = m.miesiac
JOIN occupancy occ ON occ.miesiac = m.miesiac
ORDER BY m.miesiac;
"""

DROP_VIEWS = """
DROP VIEW IF EXISTS v_miesieczne_przychody_i_oblozenie;
DROP VIEW IF EXISTS v_dzisiejszy_ruch_gosci;
"""


class Migration(migrations.Migration):
    dependencies = [
        ("reservations", "0001_initial"),
        ("payments", "0001_initial"),
        ("hotel", "0001_initial"),
        ("accounts", "0001_initial"),
    ]

    operations = [
        migrations.RunSQL(CREATE_DZIENNY_RUCH, reverse_sql="DROP VIEW IF EXISTS v_dzisiejszy_ruch_gosci;"),
        migrations.RunSQL(
            CREATE_MIESIECZNE_PRZYCHODY,
            reverse_sql="DROP VIEW IF EXISTS v_miesieczne_przychody_i_oblozenie;",
        ),
    ]
