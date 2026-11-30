"""Widoki katalogu pokoi i kategorii (publiczny odczyt, zapis dla Managera)."""

from datetime import date

from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.permissions import IsManager
from apps.reservations.services import rooms_availability_map

from .models import Room, RoomCategory
from .serializers import RoomCategorySerializer, RoomSerializer


def parse_date(value: str, field_name: str) -> date:
    """Parsuje parametr daty w formacie RRRR-MM-DD."""
    try:
        return date.fromisoformat(str(value))
    except (TypeError, ValueError):
        from rest_framework.exceptions import ValidationError

        raise ValidationError({field_name: ["Nieprawidłowy format daty (oczekiwano RRRR-MM-DD)."]})


def parse_bool(value, default: bool = False) -> bool:
    if value is None:
        return default
    return str(value).strip().lower() in {"1", "true", "yes", "tak", "on"}


class RoomListCreateView(APIView):
    """GET /api/rooms/ — katalog z filtrami; POST — dodanie pokoju (Manager).

    Filtry: ``check_in``, ``check_out``, ``guests``, ``category``.
    Domyślnie wyszukiwanie z datami zwraca wyłącznie pokoje wolne; parametr
    ``include_unavailable=true`` zwraca wszystkie pokoje z flagą ``dostepny``.
    """

    def get_permissions(self):
        if self.request.method == "POST":
            return [IsManager()]
        return [AllowAny()]

    def get(self, request):
        check_in_param = request.query_params.get("check_in")
        check_out_param = request.query_params.get("check_out")
        guests_param = request.query_params.get("guests")
        category_param = request.query_params.get("category")
        include_inactive = parse_bool(request.query_params.get("include_inactive"))
        include_unavailable = parse_bool(
            request.query_params.get("include_unavailable")
        )

        is_staff = bool(
            request.user and request.user.is_authenticated and request.user.is_reception_staff
        )
        if include_inactive and not is_staff:
            include_inactive = False

        queryset = Room.objects.select_related("category").all()
        if not include_inactive:
            queryset = queryset.filter(is_active=True)

        if category_param and str(category_param).lower() != "all":
            if str(category_param).isdigit():
                queryset = queryset.filter(category_id=int(category_param))
            else:
                queryset = queryset.filter(category__name__iexact=str(category_param))

        guests = None
        if guests_param not in (None, ""):
            try:
                guests = int(guests_param)
            except (TypeError, ValueError):
                from rest_framework.exceptions import ValidationError

                raise ValidationError({"guests": ["Liczba gości musi być liczbą całkowitą."]})
            if guests < 1:
                from rest_framework.exceptions import ValidationError

                raise ValidationError({"guests": ["Liczba gości musi być większa od zera."]})
            queryset = queryset.filter(capacity__gte=guests)

        rooms = list(queryset.order_by("number"))

        availability = None
        if check_in_param or check_out_param:
            if not (check_in_param and check_out_param):
                from rest_framework.exceptions import ValidationError

                raise ValidationError(
                    {"check_in": ["Podaj zarówno datę zameldowania, jak i wymeldowania."]}
                )
            check_in = parse_date(check_in_param, "check_in")
            check_out = parse_date(check_out_param, "check_out")
            if check_out <= check_in:
                from rest_framework.exceptions import ValidationError

                raise ValidationError(
                    {"check_out": ["Data wymeldowania musi być późniejsza niż data zameldowania."]}
                )
            availability = rooms_availability_map(rooms, check_in, check_out)
            if not include_unavailable:
                rooms = [room for room in rooms if availability.get(room.id, True)]

        serializer = RoomSerializer(
            rooms, many=True, context={"availability": availability, "request": request}
        )
        payload = serializer.data
        if availability is not None:
            payload = [dict(item, dostepny=availability.get(item["id"], False)) for item in payload]
        return Response(payload)

    def post(self, request):
        serializer = RoomSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        room = serializer.save()
        return Response(
            RoomSerializer(room, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )


class RoomDetailView(APIView):
    """GET/PATCH/DELETE /api/rooms/{id}/."""

    def get_permissions(self):
        if self.request.method in {"GET", "HEAD", "OPTIONS"}:
            return [AllowAny()]
        return [IsManager()]

    def _get_room(self, pk):
        room = Room.objects.select_related("category").filter(pk=pk).first()
        if room is None:
            from rest_framework.exceptions import NotFound

            raise NotFound("Nie znaleziono pokoju.")
        if not room.is_active:
            user = self.request.user
            if not (user and user.is_authenticated and user.is_reception_staff):
                from rest_framework.exceptions import NotFound

                raise NotFound("Nie znaleziono pokoju.")
        return room

    def get(self, request, pk):
        room = self._get_room(pk)
        return Response(RoomSerializer(room, context={"request": request}).data)

    def patch(self, request, pk):
        room = self._get_room(pk)
        serializer = RoomSerializer(
            room, data=request.data, partial=True, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        room = serializer.save()
        return Response(RoomSerializer(room, context={"request": request}).data)

    def delete(self, request, pk):
        room = self._get_room(pk)
        if room.reservations.exists():
            return Response(
                {
                    "detail": "Nie można usunąć pokoju, który posiada historię rezerwacji. "
                    "Wyłącz go z oferty zamiast usuwać."
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        room.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class RoomCategoryListCreateView(APIView):
    """GET/POST /api/room-categories/."""

    def get_permissions(self):
        if self.request.method == "POST":
            return [IsManager()]
        return [AllowAny()]

    def get(self, request):
        categories = RoomCategory.objects.all()
        return Response(RoomCategorySerializer(categories, many=True).data)

    def post(self, request):
        serializer = RoomCategorySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        category = serializer.save()
        return Response(
            RoomCategorySerializer(category).data, status=status.HTTP_201_CREATED
        )


class RoomCategoryDetailView(APIView):
    """PATCH/DELETE /api/room-categories/{id}/ (Manager)."""

    permission_classes = [IsManager]

    def patch(self, request, pk):
        category = RoomCategory.objects.filter(pk=pk).first()
        if category is None:
            return Response(
                {"detail": "Nie znaleziono kategorii."},
                status=status.HTTP_404_NOT_FOUND,
            )
        serializer = RoomCategorySerializer(category, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        category = serializer.save()
        return Response(RoomCategorySerializer(category).data)

    def delete(self, request, pk):
        category = RoomCategory.objects.filter(pk=pk).first()
        if category is None:
            return Response(
                {"detail": "Nie znaleziono kategorii."},
                status=status.HTTP_404_NOT_FOUND,
            )
        if category.rooms.exists():
            return Response(
                {"detail": "Nie można usunąć kategorii przypisanej do pokoi."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        category.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
