# Backend — Hotel Tatrzański Widok

Backend systemu rezerwacji pokoi i płatności online: **Django 5 + Django REST Framework +
PostgreSQL 16**, uruchamiany w Dockerze razem z frontendem React.

## 1. Architektura i struktura

```
React (SPA, port 3000) --HTTP/JSON + JWT--> Django/DRF (port 8000) --ORM--> PostgreSQL 16
                                   |
                                   +-- ReportLab: vouchery, potwierdzenia, karty meldunkowe
```

```
backend/
├── manage.py
├── requirements.txt
├── Dockerfile / entrypoint.sh
├── config/
│   ├── settings.py          # konfiguracja ze zmiennych środowiskowych
│   ├── urls.py / api_urls.py
│   └── wsgi.py / asgi.py
├── apps/
│   ├── accounts/            # role, users, user_roles, clients; JWT i personel
│   ├── hotel/               # room_categories, rooms
│   ├── reservations/        # rezerwacje, recepcja, raporty, dokumenty PDF
│   ├── payments/            # payments, payments_service.py (webhook, symulator)
│   └── core/                # uprawnienia, wspólne funkcje, health-check
└── tests/                   # 133 testy Django
```

Aplikacje Django odpowiadają domenom, a nie pojedynczym tabelom. Cała logika rezerwacji
jest w `apps/reservations/`, płatności w `apps/payments/`.

## 2. Tabele biznesowe i kolumny z ERD

| Tabela | Model | Kolumny biznesowe |
| :--- | :--- | :--- |
| `roles` | `accounts.Role` | `id`, `name` |
| `users` | `accounts.User` | `id`, `username` (`login`), `password_hash`, `email`, `first_name`, `last_name`, `is_active` |
| `user_roles` | `accounts.UserRole` | `id`, `user_id`, `role_id`, unikalna para |
| `clients` | `accounts.Client` | `id`, `first_name`, `last_name`, `phone`, `email`, `invoice_data`, `created_at` |
| `room_categories` | `hotel.RoomCategory` | `id`, `name`, `description` |
| `rooms` | `hotel.Room` | `id`, `category_id`, `room_number`, `name`, `capacity`, `price_per_night`, `amenities` (JSONB), `is_active` |
| `reservations` | `reservations.Reservation` | `id`, `confirmation_number`, `client_id`, `room_id`, `created_by`, `check_in_date`, `check_out_date`, `guest_count`, `total_price`, `status`, `notes`, `created_at` |
| `payments` | `payments.Payment` | `id`, `reservation_id`, `transaction_id`, `amount`, `payment_method`, `status`, `paid_at` |

Kolumny w bazie mają nazwy z ERD; w Pythonie używamy czytelnych nazw pól i mapowania
`db_column` (np. `users.username`, `reservations.check_in_date`). Dzięki temu kod jest
zrozumiały, a schemat zgodny z dokumentacją.

Dodatkowe pola wymagane przez dokumentację lub działanie aplikacji: adres klienta,
dane do faktury, opis/zdjęcie pokoju, waluta płatności, data zwrotu, termin opłacenia
rezerwacji. Django dokłada tabele infrastrukturalne (`auth_*`, `django_*`) — nie są
liczone jako tabele biznesowe.

Relacje: `roles`↔`users` przez `user_roles`, `room_categories`→`rooms`,
`clients`→`reservations`←`rooms`, `reservations`→`payments`, opcjonalny
`users`→`reservations` (`created_by`).

## 3. Widoki SQL

Tworzone w migracji `apps/reservations/migrations/0005_views_after_erd_columns.py`:

1. `v_dzisiejszy_ruch_gosci` — dzisiejsze przyjazdy i wyjazdy wraz z danymi gościa,
   pokoju, statusu rezerwacji i płatności.
2. `v_miesieczne_przychody_i_oblozenie` — przychody, zwroty, przychód netto, liczba
   płatności, zajęte/dostępne doby i procent obłożenia (ostatnie 12 miesięcy).

## 4. Konfiguracja

Skopiuj `.env.example` do `.env`. Najważniejsze zmienne: `POSTGRES_DB`, `POSTGRES_USER`,
`POSTGRES_PASSWORD`, `DJANGO_SECRET_KEY`, `DJANGO_DEBUG`, `DJANGO_ALLOWED_HOSTS`,
`PAYMENT_WEBHOOK_SECRET`, `PAYMENT_SIMULATOR_ENABLED`, `PAYMENT_EXPIRY_MINUTES`,
`EMAIL_BACKEND`, `EMAIL_HOST`, `FRONTEND_BASE_URL`.

Sekrety są wyłącznie w środowisku. W trybie `DJANGO_DEBUG=False` brak
`DJANGO_SECRET_KEY`/`PAYMENT_WEBHOOK_SECRET` zatrzymuje start aplikacji.

## 5. Uruchomienie

### Docker (zalecane)

```bash
cp .env.example .env
docker compose up --build
```

* frontend: <http://localhost:3000>
* API: <http://localhost:8000/api/health/>
* Django Admin: <http://localhost:8000/admin/>

Kontenery: `booking_frontend` (nginx, 3000), `booking_backend` (gunicorn, 8000),
`booking_db` (`postgres:16`, sieć wewnętrzna, wolumen `postgres_data`). Migracje i
`collectstatic` wykonuje `backend/entrypoint.sh`.

Dane demonstracyjne (jednorazowo):

```bash
docker compose exec backend python manage.py seed_demo
```

Odrzucanie nieopłaconych rezerwacji po terminie (cyklicznie):

```bash
docker compose exec backend python manage.py expire_unpaid_reservations
```

### Bez Dockera

Wymagany PostgreSQL 16 i Python 3.12:

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export DB_HOST=127.0.0.1 DB_PORT=5432 DB_NAME=hotel_booking DB_USER=hotel DB_PASSWORD=hotel
python manage.py migrate
python manage.py seed_demo
python manage.py runserver
```

Frontend: `npm install && npm run dev` (Vite proxuje `/api` na port 8000).

## 6. Dane demonstracyjne

`python manage.py seed_demo` tworzy **ponad 380 rekordów**: 3 role, 7 kont użytkowników,
40 klientów, 3 kategorie, 8 pokoi, 160+ rezerwacji i 160+ płatności. Rezerwacje mają
różne terminy i statusy (zrealizowane, potwierdzone, zameldowane, oczekujące, anulowane,
odrzucone), dzięki czemu raporty i recepcja mają dane. Polecenie jest idempotentne
(nie tworzy duplikatów). Kody mają format `BK-RRRR-XXXX`.

Konta deweloperskie:

| Rola | E-mail / login | Hasło |
| :--- | :--- | :--- |
| Klient | `jan.kowalski@example.com` | `Haslo123!` |
| Recepcjonista | `recepcja@tatrzanskiwidok.pl` | `Recepcja123!` |
| Manager | `manager@tatrzanskiwidok.pl` | `Manager123!` |

## 7. API

| Metoda | Ścieżka | Dostęp |
| :--- | :--- | :--- |
| POST | `/api/auth/token/` | publiczny |
| POST | `/api/auth/token/refresh/` | publiczny |
| POST | `/api/auth/register/` | publiczny (tylko klient) |
| GET | `/api/auth/me/` | JWT |
| GET | `/api/rooms/?check_in=&check_out=&guests=&category=` | publiczny |
| POST / PATCH / DELETE | `/api/rooms/`, `/api/rooms/{id}/` | Manager |
| GET / POST | `/api/room-categories/` | publiczny / Manager |
| GET / POST | `/api/reservations/` | zalogowani / publiczny (rezerwacja) |
| GET | `/api/reservations/my/` | JWT |
| GET / PATCH | `/api/reservations/{id}/` | właściciel / personel |
| PATCH | `/api/reservations/{id}/status/` | klient (anulowanie) / personel |
| GET | `/api/reservations/{code}/voucher/` | właściciel / personel / token |
| POST | `/api/payments/webhook/` | HMAC |
| POST | `/api/payments/simulate/` | token sesji / personel (tylko demo) |
| POST | `/api/payments/create-session/` | właściciel / personel |
| GET | `/api/payments/{txId}/invoice/` | właściciel / personel / token |
| GET | `/api/reception/daily-traffic/` | Recepcja / Manager |
| POST | `/api/reception/walk-in/` | Recepcja / Manager |
| POST | `/api/reception/reservations/{id}/check-in/` | Recepcja / Manager |
| POST | `/api/reception/reservations/{id}/check-out/` | Recepcja / Manager |
| POST | `/api/reception/reservations/{id}/onsite-payment/` | Recepcja / Manager |
| GET | `/api/reception/reservations/{id}/meldunek/` | Recepcja / Manager |
| GET / POST | `/api/staff/`, `/api/staff/{id}/` | Manager |
| GET | `/api/reports/monthly-revenue/?month=RRRR-MM` | Manager |
| GET | `/api/reports/occupancy-rate/?date=` | Manager |
| GET | `/api/reports/room-ranking/` | Manager |
| GET | `/api/reports/cancellations/` | Manager |
| GET | `/api/reports/daily-traffic/?date=` | Manager |
| GET | `/api/health/` | publiczny |

Statusy rezerwacji: `NOWA`, `OCZEKUJE_NA_PLATNOSC`, `POTWIERDZONA_OPLACONA`,
`ZAMELDOWANA`, `ZREALIZOWANA`, `ANULOWANA`, `ODRZUCONA`.
Statusy płatności: `PENDING`, `COMPLETED`, `FAILED`, `REFUNDED`.
Metody: `BLIK`, `Karta płatnicza`, `Szybki przelew`, `Gotówka`.

## 8. Płatności

`create_reservation` tworzy rezerwację `OCZEKUJE_NA_PLATNOSC` i płatność `PENDING`.
Frontend przechodzi do `/payment-gateway/{transaction_id}`. Symulator wysyła żądanie do
`/api/payments/simulate/`; serwer buduje zdarzenie i podpisuje je HMAC-SHA256
(`payments_service.signature_header`), po czym przetwarza je tą samą funkcją co webhook
zewnętrzny. Po `COMPLETED` rezerwacja staje się `POTWIERDZONA_OPLACONA`.
Po `FAILED` płatność jest `FAILED`, rezerwacja `ODRZUCONA`, pokój wolny.
Spóźniona wpłata dla anulowanej rezerwacji nie jest przyjmowana — płatność jest zwracana.
Powtórzone webhooki są idempotentne.

To **symulator**, nie prawdziwy Stripe/PayU. Sekret HMAC nigdy nie trafia do przeglądarki.
Symulator można wyłączyć przez `PAYMENT_SIMULATOR_ENABLED=False`.

## 9. Dokumenty PDF

* voucher rezerwacyjny — `GET /api/reservations/{code}/voucher/`,
* potwierdzenie płatności/dokument demonstracyjny — `GET /api/payments/{txId}/invoice/`,
* karta meldunkowa — `GET /api/reception/reservations/{id}/meldunek/`.

ReportLab + fonty DejaVu zapewniają polskie znaki. Dokumenty mają kontrolę dostępu
(właściciel, personel lub token sesji płatniczej). E-mail (potwierdzenie/zwrot) wysyłany
jest przez `django.core.mail`; domyślnie backend konsolowy (logi, bez realnej wysyłki).

## 10. Testy

```bash
cd backend
python manage.py test tests -v 2
```

W Dockerze (bez uruchamiania osobnego serwera):

```bash
docker compose run --rm --no-deps --entrypoint python backend manage.py test tests --noinput
```

Zakres: rejestracja, JWT, role, autoryzacja obiektowa, filtrowanie pokoi, walidacja dat
i pojemności, cena serwera, kolizje i współbieżność (`SELECT ... FOR UPDATE`), wygasanie,
webhook poprawny/błędny/duplikat/zła kwota, check-in/out, walk-in, płatność na miejscu,
raporty, PDF, migracje, widoki SQL i dane demo (133 testy).

## 11. Założenia i rozbieżności

1. **Opinie gości** — dokumentacja wspomina ocenę/komentarz, ale ERD nie ma tabeli opinii;
   nie utworzono dziewiątej tabeli. Wymaga decyzji zespołu.
2. **Operator płatności** — brak wskazanego dostawcy i kluczy; działa symulator z HMAC.
   Prawdziwy Stripe/PayU wymaga konfiguracji u dostawcy.
3. **Termin płatności** — 30 minut (`PAYMENT_EXPIRY_MINUTES`); seed ustawia dłuższy termin,
   aby rezerwacje demonstracyjne były widoczne.
4. **Anulowanie** — pełny zwrot opłaconej rezerwacji; brak opłat, bo dokumentacja ich nie definiuje.
5. **Faktura** — generowane potwierdzenie płatności jest dokumentem demonstracyjnym,
   nie fakturą VAT (brak pełnych danych prawnych).
6. **Walk-in** — rezerwacja z recepcji rozpoczyna się dnia dzisiejszego.
7. **Widok miesięczny** — obejmuje 12 miesięcy; starsze miesiące liczone z tabel.
8. **Brak workera** — wygasanie przez polecenie zarządzania, bez Celery/Redis.
9. **Docker** — frontend ma katalog główny repozytorium (nie `./frontend`), ponieważ
   przenoszenie istniejącego frontendu disruptowałoby repozytorium zespołu; kontenery,
   porty i nazwy usług są zgodne z diagramem wdrożenia.

## 12. Bezpieczeństwo

Hasła hashowane przez Django (PBKDF2), JWT, role sprawdzane po stronie serwera,
autoryzacja obiektowa rezerwacji/płatności/dokumentów, HMAC-SHA256 webhooków,
walidacja danych, ograniczone CORS, upload obrazów przez Pillow, brak sekretów w kodzie
(tylko zmienne środowiskowe), brak danych kart w logach.
