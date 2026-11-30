# Backend — Hotel Tatrzański Widok (Django + DRF + PostgreSQL 16)

Backend systemu rezerwacji pokoi i płatności online. Dokumentacja frontendu opisana jest w
[README.md](../README.md), a niniejszy plik opisuje warstwę serwerową.

## 1. Architektura

Aplikacja trójwarstwowa:

```
React 18 + Vite (SPA)  --HTTP/JSON/JWT-->  Django 5 + DRF  --ORM-->  PostgreSQL 16
        |                                        |
        └── PDF / dokumenty (backend ReportLab) ──┘
```

* **REST API** — JSON, uwierzytelnianie `Authorization: Bearer <JWT>` (SimpleJWT),
  publiczny odczyt katalogu pokoi i tworzenie rezerwacji.
* **Baza danych** — PostgreSQL 16, 8 tabel biznesowych oraz 2 widoki SQL wymagane
  dokumentacją.
* **Dokumenty** — PDF generowane po stronie serwera (ReportLab + fonty DejaVu,
  pełna obsługa polskich znaków).
* **Płatności** — wbudowany symulator bramki z podpisem HMAC-SHA256; webhook
  produkcyjny przyjmuje wyłącznie poprawnie podpisane zdarzenia.

### Struktura katalogów

```
backend/
├── manage.py
├── requirements.txt
├── Dockerfile / entrypoint.sh
├── config/
│   ├── settings.py          # konfiguracja (env)
│   ├── urls.py / api_urls.py
│   └── wsgi.py / asgi.py
└── apps/
    ├── accounts/            # role, users, user_roles, clients + JWT/personel
    ├── hotel/               # room_categories, rooms
    ├── reservations/        # reservations, usługi rezerwacji, widoki SQL
    ├── payments/            # payments, webhook HMAC, symulator bramki
    ├── reception/           # dzienny ruch gości, walk-in, check-in/out
    ├── reports/             # 5 raportów (agregacje SQL/ORM)
    ├── documents/           # PDF, e-mail
    └── core/                # uprawnienia, obsługa błędów, health-check
```

## 2. Baza danych

### Tabele biznesowe (zgodnie z dokumentacją)

| Tabela | Model | Najważniejsze kolumny |
| :--- | :--- | :--- |
| `roles` | `accounts.Role` | `name` (unikalna), `description` |
| `users` | `accounts.User` | `login` (unikalny), `email` (unikalny), `password` (hash), `first_name`, `last_name`, `is_active`, `is_staff` |
| `user_roles` | `accounts.UserRole` | `user_id`, `role_id`, `assigned_at`, unikalna para |
| `clients` | `accounts.Client` | `user_id` (opcjonalne), `first_name`, `last_name`, `email`, `phone`, `address`, `invoice_details` |
| `room_categories` | `hotel.RoomCategory` | `name` (unikalna), `description` |
| `rooms` | `hotel.Room` | `number` (unikalny), `name`, `category_id`, `capacity`, `price_per_night`, `description`, `amenities` (JSONB), `image_url`, `image`, `is_active` |
| `reservations` | `reservations.Reservation` | `code` (unikalny), `client_id`, `room_id`, `check_in`, `check_out`, `guests`, `total_price`, `status`, `notes`, `expires_at`, `checked_in_at`, `checked_out_at`, `source`, `created_by` |
| `payments` | `payments.Payment` | `transaction_id` (unikalny), `reservation_id`, `amount`, `currency`, `method`, `status`, `paid_at`, `refunded_at`, `provider`, `session_token`, `last_event_id` |

Django tworzy dodatkowo tabele infrastrukturalne (`auth_*`, `django_migrations`,
`django_session`, `django_admin_log`, `django_content_type`). Są one niezbędne do
działania frameworka (uwierzytelnianie, sesje, panel administracyjny) i **nie są
liczone jako tabele biznesowe**.

Ograniczenia bazodanowe: `check_out > check_in`, `guests >= 1`, `total_price >= 0`,
`amount >= 0`, `capacity >= 1`, `price_per_night >= 0`, unikalność kodów rezerwacji
i identyfikatorów transakcji. Indeksy: `(room_id, check_in)`, `(room_id, check_out)`,
`(room_id, status)`, `status`, `check_in`, `check_out`, `payments(reservation_id, status)`,
`payments(paid_at)`, `clients(email)`, `clients(phone)`.

### Widoki SQL (migracja `reservations.0002_sql_views`)

1. **`v_dzisiejszy_ruch_gosci`** — przyjazdy i wyjazdy na `CURRENT_DATE`:
   `rezerwacja_id, kod_rezerwacji, gosc, email, telefon, numer_pokoju, nazwa_pokoju,
   kategoria, data_zameldowania, data_wymeldowania, liczba_gosci, status_rezerwacji,
   status_platnosci, metoda_platnosci, kwota_calkowita, kierunek (PRZYJAZD/WYJAZD)`.
2. **`v_miesieczne_przychody_i_oblozenie`** — ostatnie 12 miesięcy:
   `rok, miesiac, przychody, zwroty, przychod_netto, liczba_platnosci, zajete_doby,
   dostepne_doby, oblozenie_procent`.

Widoki są odtwarzane w migracji, nie są tabelami z duplikowanymi danymi.

### Migracje

```bash
python manage.py makemigrations   # nie powinno wykryć zmian
python manage.py migrate
```

## 3. Technologie

Python 3.12, Django 5.0, Django REST Framework 3.15, SimpleJWT 5.3,
PostgreSQL 16, psycopg 3, ReportLab, Pillow, django-cors-headers, WhiteNoise,
Docker + Docker Compose. Bez Redis, Celery, GraphQL i mikroserwisów.

## 4. Konfiguracja środowiska

Skopiuj `.env.example` do `.env` i ustaw wartości. Najważniejsze zmienne:

| Zmienna | Znaczenie | Domyślnie (dev) |
| :--- | :--- | :--- |
| `DJANGO_SECRET_KEY` | klucz Django | wartość deweloperska — **zmień w produkcji** |
| `DJANGO_DEBUG` | tryb debug | `True` |
| `DJANGO_ALLOWED_HOSTS` | dozwolone hosty | `localhost,127.0.0.1,backend` |
| `DB_NAME` / `DB_USER` / `DB_PASSWORD` / `DB_HOST` / `DB_PORT` | PostgreSQL | `hotel_booking` / `hotel` / `hotel` / `db` / `5432` |
| `CORS_ALLOWED_ORIGINS` | dozwolone originy frontendu | `http://localhost:3000,http://127.0.0.1:3000` |
| `FRONTEND_BASE_URL` | link do bramki płatności | `http://localhost:3000` |
| `PAYMENT_WEBHOOK_SECRET` | sekret HMAC webhooka | wartość deweloperska — **zmień** |
| `PAYMENT_SIMULATOR_ENABLED` | symulator bramki | `True` (tylko demo) |
| `PAYMENT_EXPIRY_MINUTES` | termin opłacenia rezerwacji | `30` |
| `EMAIL_BACKEND` | backend poczty | `console` |
| `EMAIL_HOST` / `EMAIL_PORT` / ... | SMTP | — |
| `TEST_DB_NAME` | opcjonalna nazwa bazy testowej | `test_<DB_NAME>` |

Sekrety nie są przechowywane w kodzie — pochodzą wyłącznie ze środowiska.

## 5. Uruchomienie

### Docker Compose (zalecane)

```bash
cp .env.example .env      # ustaw własne sekrety
docker compose up --build
```

* frontend: <http://localhost:3000>
* API: <http://localhost:8000/api/>
* panel administracyjny: <http://localhost:8000/admin/> (oraz `/admin/` przez nginx)

Kontenery: `db` (PostgreSQL 16 + wolumen `postgres_data`), `backend` (migracje,
`collectstatic`, gunicorn), `frontend` (build Vite + nginx z proxy `/api`, `/admin`,
`/static` i `/media`). Backend czeka na healthcheck bazy; frontend na healthcheck API.

Dane demonstracyjne (jednorazowo, opcjonalnie):

```bash
docker compose exec backend python manage.py seed_demo
```

Odrzucanie nieopłaconych rezerwacji po terminie (cyklicznie, np. cron):

```bash
docker compose exec backend python manage.py expire_unpaid_reservations
```

Migracje wykonują się automatycznie przy starcie backendu; ręcznie:

```bash
docker compose exec backend python manage.py migrate
```

### Lokalnie (bez Docker)

Wymagany PostgreSQL 16.

```bash
cd backend
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

export DB_HOST=127.0.0.1 DB_PORT=5432 DB_NAME=hotel_booking DB_USER=hotel DB_PASSWORD=hotel
python manage.py migrate
python manage.py seed_demo
python manage.py runserver 0.0.0.0:8000
```

Frontend: `npm install && npm run dev` (port 3000, proxy `/api` → `http://localhost:8000`).

## 6. Konta demonstracyjne

Tworzone wyłącznie przez `seed_demo` (środowisko deweloperskie):

| Rola | E-mail (login) | Hasło |
| :--- | :--- | :--- |
| Klient | `jan.kowalski@example.com` (`jan.kowalski`) | `Haslo123!` |
| Recepcjonista | `recepcja@tatrzanskiwidok.pl` (`recepcja1`) | `Recepcja123!` |
| Manager | `manager@tatrzanskiwidok.pl` (`manager1`) | `Manager123!` |

`seed_demo` jest idempotentne (nie tworzy duplikatów) i odmawia działania przy
`DJANGO_DEBUG=False`, chyba że podano `--force`.

## 7. API

Wszystkie odpowiedzi w JSON (poza PDF). Błędy mają postać
`{"detail": "komunikat", "errors": {...}}`.

### Uwierzytelnianie

| Metoda | Ścieżka | Dostęp | Opis |
| :--- | :--- | :--- | :--- |
| POST | `/api/auth/token/` | publiczny | logowanie e-mailem lub loginem → `{access, refresh, user}` |
| POST | `/api/auth/token/refresh/` | publiczny | odświeżenie tokenu |
| POST | `/api/auth/register/` | publiczny | rejestracja klienta (rola zawsze `Klient`) |
| GET | `/api/auth/me/` | JWT | dane zalogowanego użytkownika |

### Pokoje i kategorie

| Metoda | Ścieżka | Dostęp | Opis |
| :--- | :--- | :--- | :--- |
| GET | `/api/rooms/` | publiczny | filtry `check_in`, `check_out`, `guests`, `category`; `include_unavailable`, `include_inactive` (personel) |
| POST | `/api/rooms/` | Manager | nowy pokój (obsługa `zdjeciePlik` — upload zdjęcia) |
| GET | `/api/rooms/{id}/` | publiczny | szczegóły pokoju |
| PATCH / DELETE | `/api/rooms/{id}/` | Manager | edycja / usunięcie (blokada przy historii rezerwacji) |
| GET / POST | `/api/room-categories/` | publiczny / Manager | lista / nowa kategoria |
| PATCH / DELETE | `/api/room-categories/{id}/` | Manager | edycja / usunięcie |

### Rezerwacje

| Metoda | Ścieżka | Dostęp | Opis |
| :--- | :--- | :--- | :--- |
| GET | `/api/reservations/` | JWT | personel: wszystkie; klient: własne; filtry `status`, `q`, `room`, `date` |
| GET | `/api/reservations/my/` | JWT | rezerwacje zalogowanego klienta |
| POST | `/api/reservations/` | publiczny | utworzenie rezerwacji (`201`, status `OCZEKUJE_NA_PLATNOSC`, sesja płatności) |
| GET | `/api/reservations/{id}/` | właściciel / personel | szczegóły |
| PATCH / PUT | `/api/reservations/{id}/` | personel | edycja (cena liczona od nowa) |
| PATCH | `/api/reservations/{id}/status/` | klient (tylko anulowanie) / personel | kontrolowana zmiana statusu |
| POST | `/api/reservations/{id}/cancel/` | właściciel / personel | anulowanie (pełny zwrot, jeśli opłacona) |
| GET | `/api/reservations/{code}/voucher/` | właściciel / personel / `?token=` | voucher PDF |

### Płatności

| Metoda | Ścieżka | Dostęp | Opis |
| :--- | :--- | :--- | :--- |
| POST | `/api/payments/webhook/` | publiczny + HMAC | webhook operatora (`COMPLETED`, `FAILED`, `REFUNDED`) |
| POST | `/api/payments/simulate/` | token sesji / właściciel / personel | symulator podpisanej płatności (tylko demo) |
| POST | `/api/payments/create-session/` | właściciel / personel | nowa sesja płatności (ponowna próba) |
| GET | `/api/payments/` | personel | rejestr transakcji |
| GET | `/api/payments/{txId}/invoice/` | właściciel / personel / `?token=` | potwierdzenie płatności PDF |

### Recepcja

| Metoda | Ścieżka | Dostęp | Opis |
| :--- | :--- | :--- | :--- |
| GET | `/api/reception/daily-traffic/?date=` | Recepcja/Manager | dzienny ruch gości (widok SQL dla dnia bieżącego) |
| POST | `/api/reception/walk-in/` | Recepcja/Manager | rezerwacja walk-in (od razu zameldowana i opłacona) |
| POST | `/api/reception/reservations/{id}/check-in/` | Recepcja/Manager | zameldowanie |
| POST | `/api/reception/reservations/{id}/check-out/` | Recepcja/Manager | wymeldowanie |
| POST | `/api/reception/reservations/{id}/onsite-payment/` | Recepcja/Manager | płatność na miejscu |
| GET | `/api/reception/reservations/{id}/meldunek/` | Recepcja/Manager | karta meldunkowa PDF |

### Personel

| Metoda | Ścieżka | Dostęp | Opis |
| :--- | :--- | :--- | :--- |
| GET / POST | `/api/staff/` | Manager | lista / nowe konto pracownika |
| GET / PATCH / DELETE | `/api/staff/{id}/` | Manager | szczegóły / edycja / dezaktywacja |

### Raporty (Manager)

| Metoda | Ścieżka | Opis |
| :--- | :--- | :--- |
| GET | `/api/reports/daily-traffic/?date=` | dzienny ruch (widok SQL) |
| GET | `/api/reports/monthly-revenue/?month=RRRR-MM` | przychody, zwroty, netto, podział metod/standardów, obłożenie |
| GET | `/api/reports/occupancy-rate/?date=&start_date=&end_date=` | obłożenie punktowe i okresowe |
| GET | `/api/reports/room-ranking/` | ranking pokoi i standardów (COUNT/SUM/AVG) |
| GET | `/api/reports/cancellations/` | anulowania, nieopłacone, nieudane transakcje |

`GET /api/health/` — stan API i bazy.

### Identyfikatory statusów

* Rezerwacja: `NOWA`, `OCZEKUJE_NA_PLATNOSC`, `POTWIERDZONA_OPLACONA`,
  `ZAMELDOWANA`, `ZREALIZOWANA`, `ANULOWANA`, `ODRZUCONA`.
* Płatność: `PENDING`, `COMPLETED`, `FAILED`, `REFUNDED`.
* Metody: `BLIK`, `Karta płatnicza`, `Szybki przelew`, `Gotówka`.
* Role: `Klient`, `Recepcjonista`, `Manager`.

## 8. Płatności i webhooki

1. `POST /api/reservations/` tworzy rezerwację `OCZEKUJE_NA_PLATNOSC` oraz płatność
   `PENDING` z identyfikatorem `PAY-SES-...`, kwotą z serwera i terminem
   `expires_at` (domyślnie 30 min).
2. Frontend przechodzi do `/payment-gateway/{transaction_id}`.
3. Symulator wywołuje `POST /api/payments/simulate/` z identyfikatorem transakcji,
   statusem i **tokenem sesji** (zwracanym jednorazowo przy tworzeniu rezerwacji).
4. Serwer buduje zdarzenie JSON, podpisuje je HMAC-SHA256 (`PAYMENT_WEBHOOK_SECRET`)
   i przetwarza przez tę samą ścieżkę weryfikacji co webhook zewnętrzny
   (`X-Payment-Signature: sha256=...`).
5. Po `COMPLETED` rezerwacja zmienia się na `POTWIERDZONA_OPLACONA`, płatność na
   `COMPLETED`; wysyłane jest potwierdzenie e-mail z voucherem PDF.

Cechy webhooka: weryfikacja podpisu w stałym czasie, walidacja transakcji, kwoty
i waluty, obsługa `FAILED`/`REFUNDED`, idempotencja (powtórka nie księguje
przychodu drugi raz), transakcyjność i blokada wiersza płatności. Płatność
spóźniona po anulowaniu jest przyjmowana wyłącznie po ponownej walidacji
dostępności pokoju; w przeciwnym razie jest zwracana (`REFUNDED`).

Symulator jest przeznaczony **wyłącznie do demonstracji**. Nie są to prawdziwe
transakcje Stripe/PayU/Przelewy24 — integracja z rzeczywistym operatorem wymaga
wyboru dostawcy, danych sandbox i konfiguracji jego podpisu webhooka.

## 9. E-mail

Domyślnie `EMAIL_BACKEND=django.core.mail.backends.console.EmailBackend` — wiadomości
trafiają do logów kontenera, nie są dostarczane. Aby włączyć SMTP, ustaw
`EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend` oraz `EMAIL_HOST`,
`EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_USE_TLS`.

Wysyłane wiadomości: potwierdzenie rezerwacji z voucher em PDF i potwierdzeniem
płatności (po zaksięgowaniu) oraz informacja o zwrocie po anulowaniu.

## 10. Dokumenty PDF

* `GET /api/reservations/{code}/voucher/` — voucher rezerwacyjny (dane hotelu, kod,
  gość, pokój, termin, płatność, kwota).
* `GET /api/payments/{txId}/invoice/` — **potwierdzenie płatności** (dokument
  demonstracyjny; nie jest fakturą VAT — brak kompletnych danych prawnych sprzedawcy).
* `GET /api/reception/reservations/{id}/meldunek/` — karta meldunkowa z klauzulą RODO.

Dokumenty generowane są fontami DejaVu (polskie znaki) i mają kontrolę dostępu
(właściciel, personel, token sesji płatniczej dla gościa anonimowego).

## 11. Bezpieczeństwo

* Hasła wyłącznie jako hash Django (PBKDF2), walidatory siły hasła.
* JWT (SimpleJWT) + odświeżanie; role sprawdzane po stronie serwera.
* Autoryzacja obiektowa rezerwacji, płatności i dokumentów.
* Rejestracja publiczna tworzy wyłącznie konto `Klient`.
* HMAC-SHA256 dla webhooków; sekret wyłącznie po stronie serwera.
* CORS ograniczony do skonfigurowanych originów.
* Walidacja uploadów obrazów (Pillow, limit 5 MB).
* ORM i zapytania parametryzowane (bez konkatenacji SQL).
* Logi nie zawierają haseł, sekretów ani danych kart.

## 12. Testy

Testy integracyjne wymagają PostgreSQL (SQLite nie jest używany):

```bash
cd backend
python manage.py test tests -v 2
```

W Dockerze:

```bash
docker compose exec backend python manage.py test tests -v 2
```

Zakres (131 testów): rejestracja, JWT, role, autoryzacja obiektowa, filtrowanie pokoi,
walidacja dat i pojemności, cena serwerowa, nakładanie rezerwacji, współbieżność
(`SELECT ... FOR UPDATE`, dwa wątki), ten sam dzień check-out/check-in, wygasanie
rezerwacji, webhook poprawny/błędny/duplikat/zła kwota, anulowanie, check-in/out,
walk-in, płatność na miejscu, uprawnienia Managera, 5 raportów, obłożenie, PDF-y,
migracje i widoki SQL.

Uwaga dla środowisk, w których PostgreSQL nie może usunąć bazy testowej (np. bardzo
restrykcyjny sandbox Windows): można użyć `--keepdb` oraz `TEST_DB_NAME`.

## 13. Zmiany w istniejącym froncie (integracja)

Frontend zachował wygląd i strukturę komponentów. Zmiany były ograniczone do
warstwy danych:

* `src/services/api.js` — klient HTTP z JWT, odświeżaniem, polskimi błędami DRF,
  pobieraniem PDF; bazowy adres względny `/api`.
* `src/context/BookingContext.jsx` — dane z REST API zamiast `localStorage`/mocków;
  zachowany dotychczasowy interfejs kontekstu (43 klucze) i sygnatury akcji.
* `src/components/AuthModal.jsx` — asynchroniczne logowanie/rejestracja; min. 8 znaków hasła.
* `src/components/ReceptionistView.jsx` — bieżąca data operacyjna, `await` dla walk-in
  i edycji rezerwacji.
* `src/components/ManagerView.jsx` — raporty z API, wybór miesiąca raportu 2,
  pole hasła przy tworzeniu konta pracownika.
* `src/components/DocumentsModal.jsx` — przyciski „Pobierz PDF (serwer)”.
* `vite.config.js` — proxy `/api` i `/media` do backendu w trybie dev.

## 14. Założenia i rozbieżności dokumentacji

1. **Opinie gości (1.3 dokumentacji).** Dokumentacja wymienia ocenę 1–5, komentarz,
   datę i powiązanie z rezerwacją, ale schemat ośmiu tabel nie zawiera tabeli opinii.
   Zgodnie z poleceniem **nie utworzono dziewiątej tabeli** i nie ukryto opinii
   w innych polach. Wymaganie pozostaje niezrealizowane do decyzji zespołu
   (wymaga zatwierdzenia dodatkowej tabeli, np. `reviews`).
2. **Operator płatności.** Dokumentacja podaje przykłady (Stripe/PayU/Przelewy24),
   ale nie wskazuje konkretnego dostawcy ani danych sandbox. Zaimplementowano
   w pełni działający **symulator** z podpisem HMAC; produkcyjna integracja wymaga
   decyzji o dostawcy i konfiguracji. Nie są to prawdziwe transakcje.
3. **Termin płatności.** Dokumentacja nie podaje wartości — przyjęto konfigurowalne
   **30 minut** (`PAYMENT_EXPIRY_MINUTES`). Po terminie rezerwacja jest odrzucana,
   a pokój zwalniany (polecenie `expire_unpaid_reservations`).
4. **Polityka anulowania/zwrotów.** Dokumentacja nie definiuje opłat ani zaliczek.
   Przyjęto **pełny zwrot** opłaconej rezerwacji przy anulowaniu i **pełną płatność**
   (bez zaliczek). Nie wprowadzono nieudokumentowanych opłat.
5. **Faktura VAT.** Projekt nie zawiera kompletnych danych prawnych, dlatego
   generowany dokument jest jawnie oznaczony jako **potwierdzenie płatności /
   dokument demonstracyjny**, a nie faktura VAT.
6. **Walk-in.** Rezerwacja z recepcji musi rozpoczynać się dnia dzisiejszego
   (zgodnie z procesem „gość z ulicy”); rezerwacje na przyszłość tworzy się
   standardowym endpointem.
7. **Widok `v_miesieczne_przychody_i_oblozenie`** obejmuje 12 miesięcy; dla starszych
   miesięcy raport liczy wartości bezpośrednio z tabel.
8. **Brak workera w tle.** Wygasanie rezerwacji realizuje polecenie zarządzania
   uruchamiane cyklicznie (cron / `docker compose exec`), bez Celery/Redis.
9. **Statusy** zachowano w identyfikatorach używanych przez frontend
   (`OCZEKUJE_NA_PLATNOSC`, `POTWIERDZONA_OPLACONA`, ...), a „Zrealizowana”
   odpowiada dokumentowemu „Zakończona/Realizowana”.
10. **Współbieżność** zapewnia `transaction.atomic()` + `SELECT ... FOR UPDATE`
    na wierszu pokoju; testy używają PostgreSQL (nie SQLite).

## 15. Ograniczenia

* Środowisko, w którym tworzono projekt, nie miało Dockera — pliki `Dockerfile`,
  `docker-compose.yml` i `nginx.conf` są przygotowane, ale start `docker compose
  up --build` nie został wykonany w tym środowisku. Weryfikacja: testy Django,
  build Vite oraz uruchomienie API na PostgreSQL 16 i proxy Vite.
* Testy automatyczne nie obejmują przeglądarki (brak narzędzia E2E); interfejs
  zweryfikowano przez build produkcyjny i wywołania API przez proxy.
