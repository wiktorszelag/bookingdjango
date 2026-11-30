"""Serializatory rezerwacji: odczyt (frontend) oraz zapis (walidowany serwerowo)."""

from rest_framework import serializers

from apps.core.utils import money
from apps.hotel.models import Room
from apps.payments.models import Payment
from apps.payments.serializers import payment_payload

from .models import Reservation


def _iso(value):
    if not value:
        return None
    return value.isoformat(timespec="seconds").replace("+00:00", "Z")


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
    """Reprezentacja rezerwacji zgodna z kontraktem frontendu."""

    numerPotwierdzenia = serializers.SerializerMethodField()
    kod = serializers.CharField(source="code", read_only=True)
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
    zaktualizowano = serializers.DateTimeField(source="updated_at", read_only=True)
    platnosc = serializers.SerializerMethodField()
    platnosci = serializers.SerializerMethodField()
    platnoscStatus = serializers.SerializerMethodField()
    zrodlo = serializers.CharField(source="source", read_only=True)
    terminPlatnosci = serializers.DateTimeField(source="expires_at", read_only=True)

    class Meta:
        model = Reservation
        fields = [
            "id",
            "numerPotwierdzenia",
            "kod",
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
            "zaktualizowano",
            "platnosc",
            "platnosci",
            "platnoscStatus",
            "zrodlo",
            "terminPlatnosci",
        ]

    def get_numerPotwierdzenia(self, obj: Reservation) -> str:
        return obj.confirmation_number

    def get_klient(self, obj: Reservation) -> dict:
        client = obj.client
        return {
            "id": client.id,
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
        # Token sesji udostępniamy wyłącznie w trybie symulatora; jest potrzebny
        # anonimowym gościom do wywołania symulacji płatności.
        include_token = bool(self.context.get("include_payment_token"))
        return payment_payload(payment, include_token=include_token)

    def get_platnosci(self, obj: Reservation):
        return [payment_payload(payment) for payment in obj.payments.all()]

    def get_platnoscStatus(self, obj: Reservation):
        payment = obj.latest_payment()
        return payment.status if payment else None


class ReservationCreateSerializer(serializers.Serializer):
    """Waliduje dane wejściowe rezerwacji. Kwota i status są liczone na serwerze."""

    roomId = serializers.IntegerField(required=False, min_value=1)
    room_id = serializers.IntegerField(required=False, min_value=1)
    klient = ClientInputSerializer()
    dataZameldowania = serializers.DateField(required=False)
    dataWymeldowania = serializers.DateField(required=False)
    check_in = serializers.DateField(required=False)
    check_out = serializers.DateField(required=False)
    liczbaGosci = serializers.IntegerField(required=False, min_value=1)
    guests = serializers.IntegerField(required=False, min_value=1)
    metodaPlatnosci = serializers.CharField(
        required=False, allow_blank=True, default="BLIK"
    )
    payment_method = serializers.CharField(required=False, allow_blank=True)
    uwagi = serializers.CharField(required=False, allow_blank=True, default="")
    notes = serializers.CharField(required=False, allow_blank=True)

    def to_internal_value(self, data):
        attrs = super().to_internal_value(data)

        room_id = attrs.get("roomId") or attrs.get("room_id")
        if not room_id:
            raise serializers.ValidationError({"roomId": ["Wybierz pokój do rezerwacji."]})
        try:
            room = Room.objects.select_related("category").get(pk=room_id)
        except Room.DoesNotExist:
            raise serializers.ValidationError({"roomId": ["Wybrany pokój nie istnieje."]})

        check_in = attrs.get("dataZameldowania") or attrs.get("check_in")
        check_out = attrs.get("dataWymeldowania") or attrs.get("check_out")
        if not check_in:
            raise serializers.ValidationError(
                {"dataZameldowania": ["Podaj datę zameldowania."]}
            )
        if not check_out:
            raise serializers.ValidationError(
                {"dataWymeldowania": ["Podaj datę wymeldowania."]}
            )

        guests = attrs.get("liczbaGosci") or attrs.get("guests")
        if guests is None:
            raise serializers.ValidationError({"liczbaGosci": ["Podaj liczbę gości."]})

        method = (
            attrs.get("metodaPlatnosci")
            or attrs.get("payment_method")
            or Payment.Method.BLIK
        )
        allowed_methods = [choice[0] for choice in Payment.Method.choices]
        if method not in allowed_methods:
            raise serializers.ValidationError(
                {
                    "metodaPlatnosci": [
                        "Dozwolone metody płatności: " + ", ".join(allowed_methods)
                    ]
                }
            )

        return {
            "room": room,
            "check_in": check_in,
            "check_out": check_out,
            "guests": guests,
            "method": method,
            "notes": attrs.get("uwagi") or attrs.get("notes") or "",
            "client": attrs["klient"],
        }

    def validate(self, attrs):
        if attrs["check_out"] <= attrs["check_in"]:
            raise serializers.ValidationError(
                {"dataWymeldowania": ["Data wymeldowania musi być późniejsza niż data zameldowania."]}
            )
        if attrs["guests"] > attrs["room"].capacity:
            raise serializers.ValidationError(
                {
                    "liczbaGosci": [
                        f"Pokój {attrs['room'].number} może pomieścić maksymalnie "
                        f"{attrs['room'].capacity} osób."
                    ]
                }
            )
        if not attrs["room"].is_active:
            raise serializers.ValidationError(
                {"roomId": ["Pokój jest wyłączony z oferty."]}
            )
        return attrs


class ReservationUpdateSerializer(serializers.Serializer):
    """Edycja rezerwacji przez recepcję/Managera (bez zmiany statusu)."""

    roomId = serializers.IntegerField(required=False, min_value=1)
    dataZameldowania = serializers.DateField(required=False)
    dataWymeldowania = serializers.DateField(required=False)
    liczbaGosci = serializers.IntegerField(required=False, min_value=1)
    uwagi = serializers.CharField(required=False, allow_blank=True)
    klient = ClientInputSerializer(required=False)
    status = serializers.CharField(required=False, allow_blank=True)

    def validate(self, attrs):
        check_in = attrs.get("dataZameldowania")
        check_out = attrs.get("dataWymeldowania")
        if (check_in and not check_out) or (check_out and not check_in):
            reservation = self.context.get("reservation")
            if reservation is None:
                raise serializers.ValidationError(
                    "Podaj obie daty pobytu (zameldowanie i wymeldowanie)."
                )
            check_in = check_in or reservation.check_in
            check_out = check_out or reservation.check_out
        if check_in and check_out and check_out <= check_in:
            raise serializers.ValidationError(
                {"dataWymeldowania": ["Data wymeldowania musi być późniejsza niż data zameldowania."]}
            )
        return attrs


class StatusUpdateSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=Reservation.Status.choices)
    reason = serializers.CharField(required=False, allow_blank=True, default="")
