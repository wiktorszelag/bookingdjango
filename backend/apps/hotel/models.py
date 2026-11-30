"""Modele kategorii i pokoi hotelowych (tabele: room_categories, rooms)."""

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class RoomCategory(models.Model):
    """Kategoria/standard pokoju (tabela ``room_categories``)."""

    name = models.CharField("nazwa kategorii", max_length=80, unique=True)
    description = models.TextField("opis", blank=True, default="")
    created_at = models.DateTimeField("data utworzenia", auto_now_add=True)

    class Meta:
        db_table = "room_categories"
        verbose_name = "Kategoria pokoju"
        verbose_name_plural = "Kategorie pokoi"
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class Room(models.Model):
    """Pokój/apartament hotelowy (tabela ``rooms``)."""

    number = models.CharField("numer pokoju", max_length=10, unique=True)
    name = models.CharField("nazwa pokoju", max_length=150)
    category = models.ForeignKey(
        RoomCategory,
        on_delete=models.PROTECT,
        related_name="rooms",
        verbose_name="kategoria",
    )
    capacity = models.PositiveSmallIntegerField(
        "maksymalna liczba gości",
        validators=[MinValueValidator(1), MaxValueValidator(20)],
    )
    price_per_night = models.DecimalField(
        "cena za dobę (PLN)",
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(0)],
    )
    description = models.TextField("opis", blank=True, default="")
    amenities = models.JSONField("udogodnienia", default=list, blank=True)
    image_url = models.URLField("adres zdjęcia", max_length=500, blank=True, default="")
    image = models.ImageField(
        "plik zdjęcia", upload_to="rooms/", blank=True, null=True
    )
    is_active = models.BooleanField("aktywny w ofercie", default=True)
    created_at = models.DateTimeField("data utworzenia", auto_now_add=True)
    updated_at = models.DateTimeField("data aktualizacji", auto_now=True)

    class Meta:
        db_table = "rooms"
        verbose_name = "Pokój"
        verbose_name_plural = "Pokoje"
        ordering = ["number"]
        indexes = [
            models.Index(fields=["category"], name="idx_rooms_category"),
            models.Index(fields=["is_active"], name="idx_rooms_active"),
        ]
        constraints = [
            models.CheckConstraint(
                check=models.Q(capacity__gte=1), name="chk_rooms_capacity_positive"
            ),
            models.CheckConstraint(
                check=models.Q(price_per_night__gte=0),
                name="chk_rooms_price_non_negative",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.number} — {self.name}"

    @property
    def image_address(self) -> str:
        """Zwraca adres zdjęcia: przesłany plik ma priorytet nad URL-em."""
        if self.image:
            return self.image.url
        return self.image_url
