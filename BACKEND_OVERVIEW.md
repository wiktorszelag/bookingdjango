# Backend — krótkie omówienie do obrony projektu

Dokument pomocniczy do ustnej obrony. Opisuje **rzeczywisty kod** w katalogu `backend/`.

## 1. Co robi Django w tym projekcie?

Django jest warstwą serwerową: przyjmuje żądania HTTP, uwierzytelnia użytkownika, sprawdza
uprawnienia, wykonuje logikę rezerwacji i płatności, zapisuje dane w PostgreSQL oraz generuje
PDF-y. Punkt wejścia: `backend/manage.py` i `backend/config/wsgi.py`.

## 2. Co robi Django REST Framework?

DRF zamienia modele i dane wejściowe na JSON, obsługuje statusy HTTP, serializację i błędy.
Widoki są w `apps/*/views.py`, serializatory w `apps/*/serializers.py`, a trasy w
`config/api_urls.py`. Uwierzytelnianie JWT zapewnia SimpleJWT
(`DEFAULT_AUTHENTICATION_CLASSES` w `config/settings.py`).

## 3. Co robi Django ORM?

ORM zamienia operacje na obiektach Pythona na SQL. Np. `Reservation.objects.filter(...)`
w `apps/reservations/services.py` tworzy zapytanie do PostgreSQL. Nie piszemy SQL ręcznie
poza dwoma widokami raportowymi i migracją tych widoków.

## 4. Jak są powiązane osiem tabel?

```
roles 1---N user_roles N---1 users
users 1---1 clients (opcjonalnie; gość recepcji może nie mieć konta)
clients 1---N reservations N---1 rooms
room_categories 1---N rooms
users 1---N reservations (created_by, opcjonalnie)
reservations 1---N payments
```

Tabele biznesowe: `roles`, `users`, `user_roles`, `clients`, `room_categories`, `rooms`,
`reservations`, `payments`. Tabele `auth_*`, `django_*` to infrastruktura Django.

## 5. Models, serializers, views, urls

* `apps/accounts/models.py` — `User`, `Role`, `UserRole`, `Client`.
* `apps/hotel/models.py` — `RoomCategory`, `Room`.
* `apps/reservations/models.py` — `Reservation` (statusy, noclegi, powiązania).
* `apps/payments/models.py` — `Payment` (statusy, transakcja, kwota).
* Serializatory zmieniają nazwy pól na format Reacta, np. `numerPotwierdzenia`,
  `dataZameldowania`, `platnosc`.
* Widoki (`APIView`) obsługują żądania i wywołują funkcje z `services.py` /
  `payments_service.py`.
* `config/api_urls.py` mapuje ścieżki `/api/...` na widoki.

## 6. Jak działa JWT?

`LoginView` w `apps/accounts/views.py` sprawdza login/e-mail i hasło (`check_password`),
a następnie tworzy tokeny przez `RefreshToken.for_user`. Token dostępowy jest wysyłany
w nagłówku `Authorization: Bearer ...`. Frontend przechowuje go w `localStorage`
(`src/services/api.js`) i odświeża przez `/api/auth/token/refresh/`.
Hasła są hashowane przez Django (PBKDF2) — kolumna `password_hash`.

## 7. Jak weryfikowane są role?

`User.primary_role` (`apps/accounts/models.py`) zwraca `Manager`, `Recepcjonista` lub `Klient`
na podstawie tabeli `user_roles`. Klasy `IsManager` i `IsReceptionStaff`
(`apps/core/permissions.py`) sprawdzają role w każdym widoku. Frontend jedynie ukrywa
przyciski — decyduje backend.

## 8. Jak sprawdzana jest dostępność pokoju?

Funkcja `find_conflict` (`apps/reservations/services.py`) szuka rezerwacji, dla której:

```
istniejąca.check_in < żądane.check_out
AND istniejąca.check_out > żądane.check_in
```

Czyli przedziały są półotwarte: gość może zameldować się w dniu wymeldowania poprzedniego.
Anulowane/odrzucone oraz nieopłacone po terminie rezerwacje nie blokują pokoju
(`active_blocking_filter`). Katalog pokoi korzysta z `rooms_availability_map`
(`apps/hotel/views.py`).

## 9. Jak zapobiega się overbookingowi?

`create_reservation` (`apps/reservations/services.py`) działa w `transaction.atomic()`
i najpierw robi `Room.objects.select_for_update().get(...)`. PostgreSQL blokuje wiersz pokoju,
więc drugie równoległe żądanie czeka, a potem widzi już zapisaną rezerwację i dostaje HTTP 409.
Test: `tests/test_concurrency.py` (dwa wątki, dokładnie jeden sukces).

## 10. Jak liczona jest cena?

`calculate_total` = liczba dób × `room.price_per_night`, na `Decimal`. Frontend może przysłać
dowolną kwotę, ale serializer jej nie przyjmuje — liczy się wyłącznie wartość serwera.
Przy edycji rezerwacji cena jest przeliczana ponownie.

## 11. Jak zmieniają się statusy rezerwacji?

Statusy: `NOWA`, `OCZEKUJE_NA_PLATNOSC`, `POTWIERDZONA_OPLACONA`, `ZAMELDOWANA`,
`ZREALIZOWANA`, `ANULOWANA`, `ODRZUCONA`. Dozwolone przejścia definiuje słownik
`ALLOWED_TRANSITIONS`, a egzekwuje `change_status` (`apps/reservations/services.py`).
Klient może tylko anulować własną rezerwację; recepcja może zameldować/wymeldować.

## 12. Jak działa symulator płatności i webhook?

1. `create_reservation` tworzy płatność `PENDING` i `transaction_id`.
2. Frontend otwiera `/payment-gateway/{id}`.
3. `POST /api/payments/simulate/` (`apps/payments/views.py`) sprawdza token sesji, buduje
   JSON i podpisuje go HMAC-SHA256 w `payments_service.py`.
4. Ten sam podpis przechodzi weryfikację jak webhook zewnętrzny (`X-Payment-Signature`).
5. `_apply_completed` ustawia `COMPLETED` i potwierdza rezerwację; przy błędzie —
   `FAILED` i `ODRZUCONA`, co zwalnia pokój.
6. Powtórzone zdarzenie jest ignorowane (idempotencja); spóźniona wpłata nie wskrzesza
   anulowanej rezerwacji — jest oznaczana jako `REFUNDED`.

## 13. Jak działają dwa widoki SQL?

* `v_dzisiejszy_ruch_gosci` — przyjazdy/wyjazdy na `CURRENT_DATE` (widok dla recepcji).
* `v_miesieczne_przychody_i_oblozenie` — miesięczne przychody, zwroty i obłożenie.

Tworzone są w migracji `apps/reservations/migrations/0005_views_after_erd_columns.py`.
Odczyt: `apps/reservations/reception.py` (`fetch_daily_traffic_view`) oraz
`apps/reservations/reports.py` (`month_view_row`).

## 14. Jak liczone są raporty?

`apps/reservations/reports.py`:
* dzienny ruch — widok SQL (dla dnia bieżącego) lub ORM,
* miesięczny przychód — suma płatności `COMPLETED`/`REFUNDED` i zwroty po `refunded_at`,
* obłożenie — zajęte doby / dostępne doby (aktywne pokoje × dni),
* ranking — `COUNT`, `SUM`, `AVG` po pokojach i kategoriach,
* anulowania — rezerwacje `ANULOWANA`/`ODRZUCONA` i płatności `FAILED`.

## 15. Jak Docker łączy trzy komponenty?

`docker-compose.yml`:
* `booking_frontend` — nginx serwuje Reacta na porcie 3000 i proxuje `/api` do backendu,
* `booking_backend` — gunicorn/Django na porcie 8000,
* `booking_db` — `postgres:16` w sieci wewnętrznej, wolumen `postgres_data`.

Django łączy się z bazą przez `DB_HOST=db`. Przeglądarka widzi tylko `localhost:3000`
i `localhost:8000`.

## 16. Co robią migracje Django?

Migracje opisują kolejne wersje schematu. `0001_initial` tworzy tabele, kolejne zmieniają
nazwy kolumn na zgodne z ERD (`username`, `password_hash`, `confirmation_number`,
`check_in_date`, `payment_method`), a `0005` tworzy widoki SQL. Uruchamiane są przez
`python manage.py migrate` (automatycznie w `entrypoint.sh`).

## 17. Jak generowane są dane demonstracyjne?

`apps/accounts/management/commands/seed_demo.py`. Pętle tworzą 40 klientów, 160+ rezerwacji
i płatności, 8 pokoi, 3 kategorie — ponad 380 rekordów. Kod rezerwacji ma format
`BK-RRRR-XXXX`. Ponowne uruchomienie nie tworzy duplikatów (sprawdza istniejące kody/e-maile).

---

## 15 pytań wykładowcy i krótkie odpowiedzi

1. **Dlaczego własny model użytkownika?** Bo ERD wymaga tabeli `users` z polem `username`
   i rolami w `user_roles`; Django pozwala rozszerzyć `AbstractBaseUser`.
2. **Dlaczego kolumna nazywa się `username`, a pole `login`?** `db_column="username"` mapuje
   czytelne pole Pythona na nazwę z ERD; JSON nadal używa `login` dla frontendu.
3. **Gdzie jest hasło?** Tylko hash w `password_hash`; sprawdzanie przez `check_password`.
4. **Jak działa JWT?** SimpleJWT wystawia access/refresh; backend weryfikuje podpis i termin.
5. **Czy klient może potwierdzić płatność?** Nie. Tylko webhook z poprawnym HMAC albo
   operacja personelu (`onsite-payment`). Endpoint `simulate` jest dev-only.
6. **Jak zapobiegacie podwójnej rezerwacji?** `select_for_update` na pokoju + sprawdzenie
   kolizji w tej samej transakcji.
7. **Dlaczego przedziały są półotwarte?** Gość może przyjechać w dniu wyjazdu poprzedniego;
   warunek `check_in < nowy_check_out AND check_out > nowy_check_in`.
8. **Jak liczycie cenę?** `calculate_total` (Decimal), cena z serwera, nie z formularza.
9. **Kiedy rezerwacja jest odrzucana?** Brak pokoju (409), nieudana płatność, minięcie
   terminu płatności; wtedy pokój jest wolny.
10. **Jak działają statusy?** Jawne przejścia w `ALLOWED_TRANSITIONS`; `change_status` blokuje
    niedozwolone zmiany (409).
11. **Jak zabezpieczony jest webhook?** HMAC-SHA256 z sekretem serwera, porównanie w stałym
    czasie, walidacja kwoty/waluty, idempotencja.
12. **Skąd raporty mają dane?** Z PostgreSQL, przez ORM i dwa widoki SQL; brak danych mock.
13. **Po co dwa widoki SQL?** Dokumentacja wymaga ich dla dziennego ruchu i miesięcznych
    przychodów/obłożenia; upraszczają zapytania raportowe.
14. **Jak działają PDF-y?** ReportLab + fonty DejaVu, więc polskie znaki są poprawne;
    dokumenty generowane z danych rezerwacji/płatności.
15. **Dlaczego symulator, a nie Stripe?** Dokumentacja nie wskazuje konkretnego operatora
    ani kluczy; symulator demonstruje pełny przepływ i podpis webhooka. Prawdziwa integracja
    wymaga konta i sekretów u dostawcy.

## Szybkie uruchomienie

```bash
docker compose up --build
docker compose exec backend python manage.py seed_demo
```

Aplikacja: <http://localhost:3000>, API: <http://localhost:8000/api/health/>.
