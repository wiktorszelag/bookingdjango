"""Widoki uwierzytelniania JWT, rejestracji i zarządzania personelem."""

from django.contrib.auth.models import update_last_login
from django.db.models import Q
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from apps.core.permissions import IsManager

from .models import Role, User, UserRole
from .serializers import RegisterSerializer, StaffSerializer, user_payload


def tokens_for_user(user: User) -> dict:
    """Generuje parę tokenów JWT z dodatkowymi roszczeniami."""
    refresh = RefreshToken.for_user(user)
    refresh["role"] = user.primary_role
    refresh["email"] = user.email
    refresh["name"] = user.full_name
    access = refresh.access_token
    access["role"] = user.primary_role
    access["email"] = user.email
    access["name"] = user.full_name
    return {"access": str(access), "refresh": str(refresh)}


class LoginView(APIView):
    """POST /api/auth/token/ — logowanie e-mailem lub loginem."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        data = request.data
        identifier = (
            data.get("email_or_login")
            or data.get("identifier")
            or data.get("email")
            or data.get("login")
            or ""
        )
        password = data.get("password") or ""
        identifier = str(identifier).strip()
        if not identifier or not password:
            return Response(
                {"detail": "Podaj adres e-mail (lub login) oraz hasło."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        user = (
            User.objects.filter(Q(email__iexact=identifier) | Q(login__iexact=identifier))
            .prefetch_related("roles")
            .first()
        )
        if user is None or not user.check_password(password):
            return Response(
                {"detail": "Nieprawidłowy login lub hasło."},
                status=status.HTTP_401_UNAUTHORIZED,
            )
        if not user.is_active:
            return Response(
                {
                    "detail": "Konto tego pracownika zostało zablokowane przez Managera."
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        update_last_login(None, user)
        tokens = tokens_for_user(user)
        return Response({**tokens, "user": user_payload(user)})


class RegisterView(APIView):
    """POST /api/auth/register/ — rejestracja publiczna (tylko rola Klient)."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        tokens = tokens_for_user(user)
        return Response(
            {**tokens, "user": user_payload(user)}, status=status.HTTP_201_CREATED
        )


class MeView(APIView):
    """GET /api/auth/me/ — dane zalogowanego użytkownika."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = User.objects.prefetch_related("roles").get(pk=request.user.pk)
        return Response(user_payload(user))


class StaffListCreateView(APIView):
    """GET/POST /api/staff/ — lista i tworzenie kont pracowników (Manager)."""

    permission_classes = [IsManager]

    def get(self, request):
        queryset = (
            User.objects.filter(is_superuser=False)
            .exclude(role_links__role__name=Role.KLIENT)
            .prefetch_related("roles")
            .distinct()
            .order_by("last_name", "first_name")
        )
        data = [StaffSerializer(member).data for member in queryset]
        return Response(data)

    def post(self, request):
        serializer = StaffSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        member = serializer.save()
        data = StaffSerializer(member).data
        generated = getattr(serializer, "generated_password", "")
        if generated:
            data["hasloTymczasowe"] = generated
        return Response(data, status=status.HTTP_201_CREATED)


class StaffDetailView(APIView):
    """GET/PATCH/DELETE /api/staff/{id}/ — zarządzanie kontem pracownika."""

    permission_classes = [IsManager]

    def _get_object(self, pk):
        return User.objects.prefetch_related("roles").filter(pk=pk).first()

    def get(self, request, pk):
        member = self._get_object(pk)
        if member is None:
            return Response(
                {"detail": "Nie znaleziono konta pracownika."},
                status=status.HTTP_404_NOT_FOUND,
            )
        return Response(StaffSerializer(member).data)

    def patch(self, request, pk):
        member = self._get_object(pk)
        if member is None:
            return Response(
                {"detail": "Nie znaleziono konta pracownika."},
                status=status.HTTP_404_NOT_FOUND,
            )
        if member.pk == request.user.pk and request.data.get("czyAktywny") is False:
            return Response(
                {"detail": "Nie można zablokować własnego konta."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        serializer = StaffSerializer(member, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        member = serializer.save()
        return Response(StaffSerializer(member).data)

    def delete(self, request, pk):
        member = self._get_object(pk)
        if member is None:
            return Response(
                {"detail": "Nie znaleziono konta pracownika."},
                status=status.HTTP_404_NOT_FOUND,
            )
        if member.pk == request.user.pk:
            return Response(
                {"detail": "Nie można usunąć własnego konta."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        # Konta pracowników są dezaktywowane, a nie usuwane - historia operacji
        # (rezerwacje, płatności) musi pozostać spójna.
        member.is_active = False
        member.save(update_fields=["is_active"])
        return Response(status=status.HTTP_204_NO_CONTENT)
