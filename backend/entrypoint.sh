#!/bin/sh
# Start backendu: oczekiwanie na PostgreSQL, migracje, statyki, serwer WSGI.
set -e

echo "[entrypoint] Oczekiwanie na bazę danych ${DB_HOST:-db}:${DB_PORT:-5432}..."
python - <<'PY'
import os
import socket
import time

host = os.environ.get("DB_HOST", "db")
port = int(os.environ.get("DB_PORT", "5432"))
for attempt in range(60):
    try:
        with socket.create_connection((host, port), timeout=2):
            print("[entrypoint] Baza danych jest dostępna.")
            break
    except OSError:
        time.sleep(2)
else:
    raise SystemExit("[entrypoint] Nie udało się połączyć z bazą danych.")
PY

python manage.py migrate --noinput
python manage.py collectstatic --noinput

exec gunicorn config.wsgi:application \
    --bind 0.0.0.0:8000 \
    --workers "${GUNICORN_WORKERS:-3}" \
    --timeout 60 \
    --access-logfile - \
    --error-logfile -
