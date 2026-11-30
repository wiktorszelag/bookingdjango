"""Model płatności online (tabela ``payments``)."""

import secrets

from django.core.validators import MinValueValidator
from django.db import models

from apps.reservations.models import Reservation


class Payment(models.Model):
    """Transakcja płatnicza powiązana z rezerwacją.

    Rezerwacja może mieć wiele płatności (kolejne próby, zwroty), dlatego
    tabela nie narzuca unikalności rezerwacji.
    """

    class Status(models.TextChoices):
        PENDING = "PENDING", "Oczekująca"
        COMPLETED = "COMPLETED", "Zakończona"
        FAILED = "FAILED", "Nieudana"
        REFUNDED = "REFUNDED", "Zwrócona"

    class Method(models.TextChoices):
        BLIK = "BLIK", "BLIK"
        CARD = "Karta płatnicza", "Karta płatnicza"
        TRANSFER = "Szybki przelew", "Szybki przelew"
        CASH = "Gotówka", "Gotówka (płatność na miejscu)"

    transaction_id = models.CharField(
        "identyfikator transakcji", max_length=64, unique=True
    )
    reservation = models.ForeignKey(
        Reservation,
        on_delete=models.PROTECT,
        related_name="payments",
        verbose_name="rezerwacja",
    )
    amount = models.DecimalField(
        "kwota",
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(0)],
    )
    currency = models.CharField("waluta", max_length=3, default="PLN")
    method = models.CharField(
        "metoda płatności", max_length=32, choices=Method.choices, default=Method.BLIK
    )
    status = models.CharField(
        "status transakcji",
        max_length=16,
        choices=Status.choices,
        default=Status.PENDING,
    )
    paid_at = models.DateTimeField("data księgowania", null=True, blank=True)
    refunded_at = models.DateTimeField("data zwrotu", null=True, blank=True)
    provider = models.CharField("operator płatności", max_length=32, default="symulator")
    session_token = models.CharField(
        "token sesji płatniczej", max_length=64, blank=True, default=""
    )
    last_event_id = models.CharField(
        "identyfikator ostatniego zdarzenia webhooka",
        max_length=64,
        blank=True,
        default="",
    )
    created_at = models.DateTimeField("data utworzenia", auto_now_add=True)
    updated_at = models.DateTimeField("data aktualizacji", auto_now=True)

    class Meta:
        db_table = "payments"
        verbose_name = "Płatność"
        verbose_name_plural = "Płatności"
        ordering = ["-created_at", "-id"]
        indexes = [
            models.Index(fields=["reservation", "status"], name="idx_pay_res_status"),
            models.Index(fields=["status"], name="idx_pay_status"),
            models.Index(fields=["paid_at"], name="idx_pay_paid_at"),
        ]
        constraints = [
            models.CheckConstraint(
                check=models.Q(amount__gte=0), name="chk_pay_amount_non_negative"
            )
        ]

    def __str__(self) -> str:
        return f"{self.transaction_id} ({self.status})"

    @property
    def is_final(self) -> bool:
        return self.status in {self.Status.COMPLETED, self.Status.REFUNDED}

    @staticmethod
    def generate_session_token() -> str:
        return secrets.token_urlsafe(24)

    def token_matches(self, token: str | None) -> bool:
        """Porównuje token sesji w stałym czasie (ochrona przed timing attack)."""
        if not token or not self.session_token:
            return False
        return secrets.compare_digest(str(token), str(self.session_token))
