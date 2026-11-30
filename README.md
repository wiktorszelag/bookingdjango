# Hotel Tatrzański Widok — System Rezerwacji Pokoi i Płatności Online (Booking)

Aplikacja frontendowa (React + Vite + SASS/SCSS) dla pojedynczego obiektu hotelowego **Hotel Tatrzański Widok** (`ul. Krupówki 42, 34-500 Zakopane`), w 100% zgodna z dokumentacją projektową oraz 8-tabelowym schematem bazy danych PostgreSQL (`roles`, `users`, `user_roles`, `clients`, `room_categories`, `rooms`, `reservations`, `payments`).

---

## 🛠 Technologie (Wymagania sprzętowo-programowe)
- **React 18** (Architektura SPA, Context API, History Routing)
- **Vite 5** (Bundler i środowisko deweloperskie)
- **SASS / SCSS** (Modułowe arkusze stylów, zmienne projektowe, Dark Mode, pełna responsywność RWD)
- **Recharts & Lucide React** (Wykresy analityczne w Panelu Managera oraz ikony udogodnień)
- **REST API & SimpleJWT Client** (`src/services/api.js` — warstwa komunikacji przygotowana pod backend Python / Django REST Framework oraz bazę PostgreSQL 16)

---

## 🔗 Endpointy Aplikacji SPA oraz REST API (Django REST Framework)

### Trasy widoku w przeglądarce (Frontend Routes)
| Ścieżka URL | Moduł / Widok | Opis |
| :--- | :--- | :--- |
| `/` | Moduł Publiczny (Katalog) | Wyszukiwarka wolnych pokoi hotelu wg 4 filtrów: zameldowanie (Check-in), wymeldowanie (Check-out), liczba gości oraz kategoria pokoju |
| `/client/reservations` | Panel Klienta | Podgląd własnych rezerwacji, pobieranie Voucherów PDF i Faktur, anulowanie rezerwacji |
| `/payment-gateway/:transactionId` | Symulator Bramki Płatniczej | Dedykowana strona autoryzacji płatności online (BLIK, Karta Visa/Mastercard, Szybki przelew PayU) i wysyłki Webhooka |
| `/booking-confirmation/:code` | Ekran Potwierdzenia | Widok po powrocie z bramki płatności z kodem `#BK-2026-XXXX` i pobraniem Vouchera PDF |
| `/reception` | Panel Recepcjonisty | Dzienny ruch gości (Check-in / Check-out), kolorystyczny grafik dostępności pokoi, rezerwacje Walk-in, Karty Meldunkowe |
| `/manager` | Panel Managera | Zarządzanie pokojami i cennikami (CRUD zgodny z tabelą `rooms`), konta pracowników i role, rejestr transakcji oraz 5 raportów systemowych |

### Endpointy REST API (`src/services/api.js`)
- `POST /api/auth/token/` — Logowanie i pobranie tokenu JWT (`Authorization: Bearer <token>`)
- `POST /api/auth/register/` — Rejestracja nowego konta klienta
- `GET /api/rooms/?check_in=...&check_out=...&guests=...&category=...` — Pobranie i filtrowanie dostępnych pokoi (eliminacja Overbookingu)
- `POST /api/reservations/` — Utworzenie rezerwacji ze statusem `OCZEKUJE_NA_PLATNOSC` (`201 Created`) i wygenerowanie sesji płatniczej
- `POST /api/payments/webhook/` — Endpoint odbierający podpisany kryptograficznie Webhook z bramki płatniczej (`COMPLETED` / `FAILED`)
- `GET /api/reservations/:code/voucher/` — Wygenerowanie Elektronicznego Vouchera Rezerwacyjnego PDF
- `GET /api/payments/:txId/invoice/` — Wygenerowanie Potwierdzenia Transakcji Płatniczej (Faktura PDF)
- `GET /api/reception/daily-traffic/` — Raport dziennego ruchu dla recepcji (`v_dzisiejszy_ruch_gosci`)
- `GET /api/reports/monthly-revenue/` — Miesięczny raport przychodów i płatności online (`v_miesieczne_przychody_i_oblozenie`)
- `GET /api/reports/occupancy-rate/` — Raport obłożenia obiektu (*Occupancy Rate*)
- `GET /api/reports/room-ranking/` — Ranking popularności pokoi (`COUNT`, `SUM`, `AVG`, `GROUP BY`)
- `GET /api/reports/cancellations/` — Raport anulowanych rezerwacji i utraconych przychodów

---

## 🚀 Uruchomienie projektu lokalnie

1. Instalacja zależności:
```bash
npm install
```

2. Uruchomienie serwera deweloperskiego:
```bash
npm run dev
```
Aplikacja będzie dostępna pod adresem: `http://localhost:3000`

3. Budowanie wersji produkcyjnej:
```bash
npm run build
```

---

## 🖥 Backend Django + PostgreSQL 16

Backend REST API znajduje się w katalogu `backend/`. Pełna dokumentacja techniczna
(architektura, tabele, widoki SQL, endpointy, konfiguracja poczty, symulator płatności,
testy, założenia i rozbieżności dokumentacji) znajduje się w
[`backend/README.md`](backend/README.md). Krótkie omówienie mechanizmów do obrony projektu
znajduje się w [`BACKEND_OVERVIEW.md`](BACKEND_OVERVIEW.md).

### Szybki start (Docker Compose)

```bash
cp .env.example .env
docker compose up --build
```

* Frontend: `http://localhost:3000`
* API Django: `http://localhost:8000/api/`
* Panel administracyjny: `http://localhost:8000/admin/`

Dane demonstracyjne (konta klienta, recepcji i Managera, pokoje, rezerwacje, płatności):

```bash
docker compose exec backend python manage.py seed_demo
```

### Szybki start (bez Dockera)

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo
python manage.py runserver
```

Frontend w drugim terminalu: `npm install && npm run dev` (proxy `/api` do backendu).

### Konta demonstracyjne (tylko środowisko lokalne)

| Rola | E-mail | Hasło |
| :--- | :--- | :--- |
| Klient | `jan.kowalski@example.com` | `Haslo123!` |
| Recepcjonista | `recepcja@tatrzanskiwidok.pl` | `Recepcja123!` |
| Manager | `manager@tatrzanskiwidok.pl` | `Manager123!` |

### Testy backendu

```bash
cd backend
python manage.py test tests -v 2
```

Testy integracyjne wymagają PostgreSQL 16 (m.in. test współbieżnych rezerwacji).

