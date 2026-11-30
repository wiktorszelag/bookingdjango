"""Model rezerwacji (tabela ``reservations``)."""

from datetime import date
from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone

from apps.accounts.models import Client
from apps.hotel.models import Room


class Reservation(models.Model):
    """Rezerwacja pobytu w pokoju hotelowym.

    Kod rezerwacji przechowywany jest bez znaku ``#`` (np. ``BK-2026-7841``),
    natomiast API udostępnia go jako ``numerPotwierdzenia`` ze znakiem ``#``.
    """

    class Status(models.TextChoices):
        NOWA = "NOWA", "Nowa"
        OCZEKUJE_NA_PLATNOSC = "OCZEKUJE_NA_PLATNOSC", "Oczekująca na płatność"
        POTWIERDZONA_OPLACONA = "POTWIERDZONA_OPLACONA", "Potwierdzona / Opłacona"
        ZAMELDOWANA = "ZAMELDOWANA", "Zameldowana"
        ZREALIZOWANA = "ZREALIZOWANA", "Zrealizowana"
        ANULOWANA = "ANULOWANA", "Anulowana"
        ODRZUCONA = "ODRZUCONA", "Odrzucona"

    #: Statusy blokujące dostępność pokoju w danym terminie.
    BLOCKING_STATUSES = (
        Status.NOWA,
        Status.OCZEKUJE_NA_PLATNOSC,
        Status.POTWIERDZONA_OPLACONA,
        Status.ZAMELDOWANA,
    )
    #: Statusy końcowe (nie mogą zostać potwierdzone bez ponownej walidacji).
    TERMINAL_STATUSES = (Status.ANULOWANA, Status.ODRZUCONA, Status.ZREALIZOWANA)

    code = models.CharField("kod rezerwacji", max_length=24, unique=True)
    client = models.ForeignKey(
        Client,
        on_delete=models.PROTECT,
        related_name="reservations",
        verbose_name="klient",
    )
    room = models.ForeignKey(
        Room,
        on_delete=models.PROTECT,
        related_name="reservations",
        verbose_name="pokój",
    )
    check_in = models.DateField("data zameldowania")
    check_out = models.DateField("data wymeldowania")
    guests = models.PositiveSmallIntegerField(
        "liczba gości", validators=[MinValueValidator(1)]
    )
    total_price = models.DecimalField(
        "całkowity koszt pobytu",
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(0)],
    )
    status = models.CharField(
        "status rezerwacji",
        max_length=32,
        choices=Status.choices,
        default=Status.OCZEKUJE_NA_PLATNOSC,
    )
    notes = models.TextField("uwagi gościa", blank=True, default="")
    source = models.CharField(
        "źródło rezerwacji",
        max_length=20,
        choices=[("ONLINE", "Rezerwacja online"), ("RECEPCJA", "Recepcja (walk-in)")],
        default="ONLINE",
    )
    expires_at = models.DateTimeField(
        "termin opłacenia", null=True, blank=True
    )
    checked_in_at = models.DateTimeField("data zameldowania (operacyjna)", null=True, blank=True)
    checked_out_at = models.DateTimeField("data wymeldowania (operacyjna)", null=True, blank=True)
    created_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_reservations",
        verbose_name="utworzona przez",
    )
    created_at = models.DateTimeField("data utworzenia", auto_now_add=True)
    updated_at = models.DateTimeField("data aktualizacji", auto_now=True)

    class Meta:
        db_table = "reservations"
        verbose_name = "Rezerwacja"
        verbose_name_plural = "Rezerwacje"
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["room", "check_in"], name="idx_res_room_checkin"),
            models.Index(fields=["room", "check_out"], name="idx_res_room_checkout"),
            models.Index(fields=["status"], name="idx_res_status"),
            models.Index(fields=["check_in"], name="idx_res_checkin"),
            models.Index(fields=["check_out"], name="idx_res_checkout"),
            models.Index(fields=["room", "status"], name="idx_res_room_status"),
        ]
        constraints = [
            models.CheckConstraint(
                check=models.Q(check_out__gt=models.F("check_in")),
                name="chk_res_checkout_after_checkin",
            ),
            models.CheckConstraint(
                check=models.Q(guests__gte=1), name="chk_res_guests_positive"
            ),
            models.CheckConstraint(
                check=models.Q(total_price__gte=0), name="chk_res_price_non_negative"
            ),
        ]

    def __str__(self) -> str:
        return f"{self.confirmation_number} ({self.room.number})"

    # --- Właściwości pomocnicze ----------------------------------------------
    @property
    def confirmation_number(self) -> str:
        """Kod rezerwacji w formacie prezentowanym w interfejsie."""
        return f"#{self.code}"

    @property
    def nights(self) -> int:
        """Liczba dób pobytu."""
        return max(1, (self.check_out - self.check_in).days)

    @property
    def is_blocking(self) -> bool:
        """Czy rezerwacja blokuje pokój (z uwzględnieniem wygaśnięcia płatności)."""
        if self.status not in self.BLOCKING_STATUSES:
            return False
        if (
            self.status == self.Status.OCZEKUJE_NA_PLATNOSC
            and self.expires_at
            and self.expires_at < timezone.now()
        ):
            return False
        return True

    def is_owned_by(self, user) -> bool:
        """Czy rezerwacja należy do zalogowanego klienta."""
        if not user or not user.is_authenticated:
            return False
        return bool(self.client_id and self.client.user_id == user.id)

    def overlaps(self, check_in: date, check_out: date) -> bool:
        """Test przecięcia w przedziałach półotwartych [check_in, check_out)."""
        return self.check_in < check_out and self.check_out > check_in

    def latest_payment(self):
        """Najnowsza płatność powiązana z rezerwacją."""
        return self.payments.order_by("-created_at", "-id").first()

    @property
    def paid_amount(self) -> Decimal:
        """Suma zaksięgowanych wpłat."""
        return sum(
            (payment.amount for payment in self.payments.filter(status="COMPLETED")),
            Decimal("0.00"),
        )

    @property
    def is_paid(self) -> bool:
        latest = self.latest_payment()
        return bool(latest and latest.status == "COMPLETED")
