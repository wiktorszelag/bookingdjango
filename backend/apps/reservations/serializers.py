"""Serializatory rezerwacji (format JSON zgodny z frontendem)."""

from rest_framework import serializers

from apps.core.utils import money
from apps.hotel.models import Room
from apps.payments.models import Payment
from apps.payments.serializers import payment_payload

from .models import Reservation


class ClientInputSerializer(serializers.Serializer):
    imie = serializers.CharField(max_length=100)
    nazwisko = serializers.CharField(max_length=100)
    email = serializers.EmailField(max_length=254)
    telefon = serializers.CharField(max_length=30)
    adres = serializers.CharField(max_length=255)
    daneFaktury = serializers.CharField(
        max_length=255, required=False, allow_blank=True, default=""
    )


class ReservationSerializer(serializers.ModelSerializer):
    """Reprezentacja rezerwacji oczekiwana przez React (nazwy pól po polsku)."""

    numerPotwierdzenia = serializers.SerializerMethodField()
    roomId = serializers.IntegerField(source="room_id", read_only=True)
    roomNazwa = serializers.CharField(source="room.name", read_only=True)
    kategoria = serializers.CharField(source="room.category.name", read_only=True)
    klient = serializers.SerializerMethodField()
    dataZameldowania = serializers.DateField(source="check_in", read_only=True)
    dataWymeldowania = serializers.DateField(source="check_out", read_only=True)
    liczbaGosci = serializers.IntegerField(source="guests", read_only=True)
    kwotaCalkowita = serializers.SerializerMethodField()
    status = serializers.CharField(read_only=True)
    uwagi = serializers.CharField(source="notes", read_only=True)
    createdAt = serializers.DateTimeField(source="created_at", read_only=True)
    platnosc = serializers.SerializerMethodField()

    class Meta:
        model = Reservation
        fields = [
            "id",
            "numerPotwierdzenia",
            "roomId",
            "roomNazwa",
            "kategoria",
            "klient",
            "dataZameldowania",
            "dataWymeldowania",
            "liczbaGosci",
            "kwotaCalkowita",
            "status",
            "uwagi",
            "createdAt",
            "platnosc",
        ]

    def get_numerPotwierdzenia(self, obj: Reservation) -> str:
        return obj.confirmation_number

    def get_klient(self, obj: Reservation) -> dict:
        client = obj.client
        return {
            "imie": client.first_name,
            "nazwisko": client.last_name,
            "email": client.email,
            "telefon": client.phone,
            "adres": client.address,
            "daneFaktury": client.invoice_details or "",
        }

    def get_kwotaCalkowita(self, obj: Reservation):
        return money(obj.total_price)

    def get_platnosc(self, obj: Reservation):
        payment = obj.latest_payment()
        if payment is None:
            return None
        include_token = bool(self.context.get("include_payment_token"))
        return payment_payload(payment, include_token=include_token)


class ReservationCreateSerializer(serializers.Serializer):
    """Dane wejściowe rezerwacji; kwota i status liczone są na serwerze."""

    roomId = serializers.IntegerField(min_value=1)
    klient = ClientInputSerializer()
    dataZameldowania = serializers.DateField()
    dataWymeldowania = serializers.DateField()
    liczbaGosci = serializers.IntegerField(min_value=1)
    metodaPlatnosci = serializers.ChoiceField(
        choices=Payment.Method.choices, default=Payment.Method.BLIK
    )
    uwagi = serializers.CharField(required=False, allow_blank=True, default="")

    def validate(self, attrs):
        try:
            room = Room.objects.select_related("category").get(pk=attrs["roomId"])
        except Room.DoesNotExist:
            raise serializers.ValidationError({"roomId": ["Wybrany pokój nie istnieje."]})
        if not room.is_active:
            raise serializers.ValidationError({"roomId": ["Pokój jest wyłączony z oferty."]})
        if attrs["dataWymeldowania"] <= attrs["dataZameldowania"]:
            raise serializers.ValidationError(
                {"dataWymeldowania": ["Data wymeldowania musi być późniejsza niż data zameldowania."]}
            )
        if attrs["liczbaGosci"] > room.capacity:
            raise serializers.ValidationError(
                {"liczbaGosci": [f"Pokój {room.number} mieści maksymalnie {room.capacity} osób."]}
            )
        attrs["room"] = room
        return attrs


class ReservationUpdateSerializer(serializers.Serializer):
    """Edycja rezerwacji przez recepcję/Managera (bez zmiany statusu)."""

    roomId = serializers.IntegerField(required=False, min_value=1)
    dataZameldowania = serializers.DateField(required=False)
    dataWymeldowania = serializers.DateField(required=False)
    liczbaGosci = serializers.IntegerField(required=False, min_value=1)
    uwagi = serializers.CharField(required=False, allow_blank=True)
    klient = ClientInputSerializer(required=False)

    def validate(self, attrs):
        check_in = attrs.get("dataZameldowania")
        check_out = attrs.get("dataWymeldowania")
        if (check_in and not check_out) or (check_out and not check_in):
            reservation = self.context["reservation"]
            check_in = check_in or reservation.check_in
            check_out = check_out or reservation.check_out
        if check_in and check_out and check_out <= check_in:
            raise serializers.ValidationError(
                {"dataWymeldowania": ["Data wymeldowania musi być późniejsza niż data zameldowania."]}
            )
        return attrs


class StatusUpdateSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=Reservation.Status.choices)
