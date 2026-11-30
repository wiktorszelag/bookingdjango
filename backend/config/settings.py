"""Konfiguracja projektu Django dla systemu rezerwacji Hotelu Tatrzański Widok.

Wszystkie sekrety i parametry środowiskowe pobierane są z zmiennych środowiskowych
(patrz .env.example). Wartości domyślne są przeznaczone wyłącznie do pracy
deweloperskiej i są jawnie oznaczone jako nieprodukcyjne.
"""

import os
from datetime import timedelta
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent


def env_bool(name: str, default: bool = False) -> bool:
    """Odczytuje zmienną środowiskową jako wartość logiczną."""
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on", "tak"}


def env_int(name: str, default: int) -> int:
    """Odczytuje zmienną środowiskową jako liczbę całkowitą."""
    try:
        return int(os.environ.get(name, default))
    except (TypeError, ValueError):
        return default


def env_list(name: str, default: str = "") -> list[str]:
    """Odczytuje zmienną środowiskową jako listę oddzieloną przecinkami."""
    raw = os.environ.get(name, default)
    return [item.strip() for item in raw.split(",") if item.strip()]


# --- Podstawowe ustawienia bezpieczeństwa -------------------------------------
SECRET_KEY = os.environ.get(
    "DJANGO_SECRET_KEY",
    "dev-only-insecure-secret-key-change-me-in-production-1234567890",
)
DEBUG = env_bool("DJANGO_DEBUG", True)

ALLOWED_HOSTS = env_list(
    "DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,0.0.0.0,backend"
)

CSRF_TRUSTED_ORIGINS = env_list(
    "DJANGO_CSRF_TRUSTED_ORIGINS",
    "http://localhost:3000,http://127.0.0.1:3000,http://localhost:8000",
)

# --- Aplikacje ----------------------------------------------------------------
INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # biblioteki zewnętrzne
    "rest_framework",
    "corsheaders",
    # aplikacje biznesowe
    "apps.accounts",
    "apps.hotel",
    "apps.reservations",
    "apps.payments",
    "apps.reception",
    "apps.reports",
    "apps.documents",
]

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

# --- Baza danych: PostgreSQL 16 (wymagane przez dokumentację) -----------------
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.environ.get("DB_NAME", "hotel_booking"),
        "USER": os.environ.get("DB_USER", "hotel"),
        "PASSWORD": os.environ.get("DB_PASSWORD", "hotel"),
        "HOST": os.environ.get("DB_HOST", "127.0.0.1"),
        "PORT": os.environ.get("DB_PORT", "5432"),
        "CONN_MAX_AGE": env_int("DB_CONN_MAX_AGE", 60),
        "OPTIONS": {},
    }
}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Nazwa bazy testowej można nadpisać zmienną środowiskową (przydatne, gdy
# środowisko nie pozwala na usuwanie baz danych - testy uruchamiane z --keepdb).
if os.environ.get("TEST_DB_NAME"):
    DATABASES["default"]["TEST"] = {"NAME": os.environ["TEST_DB_NAME"]}

# --- Uwierzytelnianie ---------------------------------------------------------
AUTH_USER_MODEL = "accounts.User"

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 8},
    },
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# --- Internacjonalizacja ------------------------------------------------------
LANGUAGE_CODE = "pl"
TIME_ZONE = "Europe/Warsaw"
USE_I18N = True
USE_TZ = True

# --- Pliki statyczne i media --------------------------------------------------
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"
# WhiteNoise serwuje statyki panelu administracyjnego w kontenerze produkcyjnym.
STATICFILES_STORAGE = "whitenoise.storage.CompressedStaticFilesStorage"
WHITENOISE_MAX_AGE = 31536000

# Limit rozmiaru przesyłanych zdjęć (bezpieczeństwo uploadu)
DATA_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024

# --- Django REST Framework ----------------------------------------------------
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": (
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ),
    "DEFAULT_PERMISSION_CLASSES": ("rest_framework.permissions.AllowAny",),
    "DEFAULT_RENDERER_CLASSES": ("rest_framework.renderers.JSONRenderer",),
    "EXCEPTION_HANDLER": "apps.core.exceptions.api_exception_handler",
    # Kwoty pieniężne muszą być liczbami w JSON (frontend wywołuje .toFixed)
    "COERCE_DECIMAL_TO_STRING": False,
    "DATE_FORMAT": "%Y-%m-%d",
    "DATETIME_FORMAT": "%Y-%m-%dT%H:%M:%SZ",
    "TEST_REQUEST_DEFAULT_FORMAT": "json",
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=env_int("JWT_ACCESS_MINUTES", 60)),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=env_int("JWT_REFRESH_DAYS", 7)),
    "ROTATE_REFRESH_TOKENS": False,
    "BLACKLIST_AFTER_ROTATION": False,
    "AUTH_HEADER_TYPES": ("Bearer",),
    "USER_ID_FIELD": "id",
    "USER_ID_CLAIM": "user_id",
}

# --- CORS ---------------------------------------------------------------------
CORS_ALLOWED_ORIGINS = env_list(
    "CORS_ALLOWED_ORIGINS",
    "http://localhost:3000,http://127.0.0.1:3000,http://localhost:5173,http://127.0.0.1:5173",
)
CORS_ALLOW_CREDENTIALS = False
CORS_ALLOW_HEADERS = [
    "accept",
    "authorization",
    "content-type",
    "origin",
    "user-agent",
    "x-payment-signature",
    "x-requested-with",
]

# --- Płatności (symulator bramki) --------------------------------------------
# Adres aplikacji React wykorzystywany w linkach przekierowania do bramki.
FRONTEND_BASE_URL = os.environ.get("FRONTEND_BASE_URL", "http://localhost:3000")
# Sekret HMAC służy do podpisywania i weryfikacji webhooków. NIGDY nie jest
# wysyłany do przeglądarki - symulator po stronie serwera podpisuje zdarzenie.
PAYMENT_WEBHOOK_SECRET = os.environ.get(
    "PAYMENT_WEBHOOK_SECRET", "dev-webhook-secret-change-me-0123456789"
)
PAYMENT_SIMULATOR_ENABLED = env_bool("PAYMENT_SIMULATOR_ENABLED", DEBUG)
PAYMENT_CURRENCY = os.environ.get("PAYMENT_CURRENCY", "PLN")
# Domyślny czas na opłacenie rezerwacji (założenie implementacyjne - dokumentacja
# nie podaje konkretnej wartości).
PAYMENT_EXPIRY_MINUTES = env_int("PAYMENT_EXPIRY_MINUTES", 30)
# Tolerancja zegara dla podpisanych webhooków (opcjonalny nagłówek timestamp).
WEBHOOK_TIMESTAMP_TOLERANCE_SECONDS = env_int("WEBHOOK_TIMESTAMP_TOLERANCE_SECONDS", 300)

# --- Poczta elektroniczna -----------------------------------------------------
# Domyślnie konsola (rozwój). W produkcji należy ustawić EMAIL_BACKEND=smtp.
EMAIL_BACKEND = os.environ.get(
    "EMAIL_BACKEND", "django.core.mail.backends.console.EmailBackend"
)
EMAIL_HOST = os.environ.get("EMAIL_HOST", "localhost")
EMAIL_PORT = env_int("EMAIL_PORT", 587)
EMAIL_HOST_USER = os.environ.get("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.environ.get("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = env_bool("EMAIL_USE_TLS", True)
DEFAULT_FROM_EMAIL = os.environ.get(
    "DEFAULT_FROM_EMAIL", "recepcja@tatrzanskiwidok.pl"
)

# --- Dane obiektu (wykorzystywane w dokumentach PDF) --------------------------
HOTEL_INFO = {
    "nazwa": os.environ.get("HOTEL_NAME", "Hotel Tatrzański Widok"),
    "podtytul": os.environ.get(
        "HOTEL_SUBTITLE", "System Rezerwacji Pokoi i Płatności Online"
    ),
    "adres": os.environ.get("HOTEL_ADDRESS", "ul. Krupówki 42, 34-500 Zakopane"),
    # NIP fikcyjny - dane demonstracyjne, nie stanowią dokumentu podatkowego.
    "nip": os.environ.get("HOTEL_NIP", "736-100-44-22"),
    "telefon": os.environ.get("HOTEL_PHONE", "+48 18 201 42 00"),
    "email": os.environ.get("HOTEL_EMAIL", "recepcja@tatrzanskiwidok.pl"),
}

# --- Logowanie -----------------------------------------------------------------
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "verbose": {
            "format": "[{asctime}] {levelname} {name}: {message}",
            "style": "{",
        }
    },
    "handlers": {
        "console": {"class": "logging.StreamHandler", "formatter": "verbose"},
    },
    "root": {"handlers": ["console"], "level": os.environ.get("LOG_LEVEL", "INFO")},
    # Nie logujemy danych wrażliwych (hasła, karty, sekrety).
    "loggers": {
        "django.security": {"handlers": ["console"], "level": "WARNING"},
    },
}

# --- Bezpieczeństwo wdrożenia produkcyjnego -----------------------------------
if not DEBUG:
    # W trybie produkcyjnym sekrety muszą pochodzić wyłącznie ze środowiska.
    if not os.environ.get("DJANGO_SECRET_KEY"):
        raise ImproperlyConfigured(
            "DJANGO_SECRET_KEY musi być ustawiony, gdy DJANGO_DEBUG=False."
        )
    if not os.environ.get("PAYMENT_WEBHOOK_SECRET"):
        raise ImproperlyConfigured(
            "PAYMENT_WEBHOOK_SECRET musi być ustawiony, gdy DJANGO_DEBUG=False."
        )
    SECURE_CONTENT_TYPE_NOSNIFF = True
    SECURE_REFERRER_POLICY = "same-origin"
    SESSION_COOKIE_HTTPONLY = True
    CSRF_COOKIE_HTTPONLY = False
    X_FRAME_OPTIONS = "DENY"
    SECURE_BROWSER_XSS_FILTER = True
    if env_bool("DJANGO_SECURE_SSL_REDIRECT", False):
        SECURE_SSL_REDIRECT = True
        SESSION_COOKIE_SECURE = True
        CSRF_COOKIE_SECURE = True

FILE_UPLOAD_PERMISSIONS = 0o640
