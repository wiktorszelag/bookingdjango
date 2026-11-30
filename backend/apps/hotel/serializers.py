"""Serializatory pokoi i kategorii (format zgodny z frontendem)."""

from decimal import Decimal

from rest_framework import serializers

from apps.core.utils import money

from .models import Room, RoomCategory


class RoomCategorySerializer(serializers.ModelSerializer):
    liczbaPokoi = serializers.SerializerMethodField()

    class Meta:
        model = RoomCategory
        fields = ["id", "name", "description", "liczbaPokoi"]

    def get_liczbaPokoi(self, obj: RoomCategory) -> int:
        return obj.rooms.count()


class RoomSerializer(serializers.ModelSerializer):
    """Serializator pokoju; nazwy pól odpowiadają kontraktowi frontendu."""

    numerPokoju = serializers.CharField(source="number", max_length=10)
    nazwa = serializers.CharField(source="name", max_length=150)
    categoryId = serializers.PrimaryKeyRelatedField(
        source="category", queryset=RoomCategory.objects.all()
    )
    kategoria = serializers.CharField(source="category.name", read_only=True)
    pojemnosc = serializers.IntegerField(source="capacity", min_value=1, max_value=20)
    cenaZaDobe = serializers.DecimalField(
        source="price_per_night", max_digits=10, decimal_places=2, min_value=Decimal("0")
    )
    udogodnienia = serializers.ListField(
        source="amenities",
        child=serializers.CharField(max_length=120),
        required=False,
        allow_empty=True,
    )
    czyAktywny = serializers.BooleanField(source="is_active", required=False, default=True)
    zdjecie = serializers.CharField(
        source="image_url", required=False, allow_blank=True, max_length=500
    )
    zdjeciePlik = serializers.ImageField(
        source="image", required=False, allow_null=True, write_only=True
    )
    opis = serializers.CharField(
        source="description", required=False, allow_blank=True, default=""
    )
    dostepny = serializers.SerializerMethodField()
    id = serializers.IntegerField(read_only=True)

    class Meta:
        model = Room
        fields = [
            "id",
            "numerPokoju",
            "nazwa",
            "categoryId",
            "kategoria",
            "pojemnosc",
            "cenaZaDobe",
            "udogodnienia",
            "czyAktywny",
            "zdjecie",
            "zdjeciePlik",
            "opis",
            "dostepny",
        ]

    def get_dostepny(self, obj: Room):
        """Informacja o dostępności w terminie przekazanym w kontekście widoku."""
        availability = self.context.get("availability")
        if availability is None:
            return None
        return bool(availability.get(obj.id, True))

    def validate_udogodnienia(self, value):
        if value is None:
            return []
        if len(value) > 30:
            raise serializers.ValidationError("Maksymalnie 30 udogodnień.")
        return [str(item).strip() for item in value if str(item).strip()]

    def validate_zdjeciePlik(self, value):
        if value is None:
            return value
        if value.size > 5 * 1024 * 1024:
            raise serializers.ValidationError("Zdjęcie nie może przekraczać 5 MB.")
        # DRF ImageField weryfikuje plik przez Pillow (poprawność obrazu).
        return value

    def to_representation(self, instance):
        data = super().to_representation(instance)
        data["cenaZaDobe"] = money(instance.price_per_night)
        # Zdjęcie: przesłany plik ma priorytet nad adresem URL.
        if instance.image:
            try:
                data["zdjecie"] = instance.image.url
            except ValueError:
                data["zdjecie"] = ""
        return data
