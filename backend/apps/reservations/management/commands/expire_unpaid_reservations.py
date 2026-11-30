"""Polecenie zarządzania: odrzucanie nieopłaconych rezerwacji po terminie.

Uruchamiane cyklicznie (np. cron / docker compose run) zwalnia pokoje
zarezerwowane przez gości, którzy nie opłacili pobytu w wyznaczonym czasie.
"""

from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.reservations.models import Reservation
from apps.reservations.services import expire_reservation


class Command(BaseCommand):
    help = "Odrzuca rezerwacje OCZEKUJE_NA_PLATNOSC, dla których minął termin płatności."

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Tylko wypisz rezerwacje do wygaśnięcia, bez zmiany danych.",
        )

    def handle(self, *args, **options):
        now = timezone.now()
        expired = Reservation.objects.filter(
            status=Reservation.Status.OCZEKUJE_NA_PLATNOSC,
            expires_at__isnull=False,
            expires_at__lt=now,
        ).order_by("expires_at")

        count = 0
        for reservation in expired.iterator():
            if options["dry_run"]:
                self.stdout.write(
                    f"[dry-run] {reservation.confirmation_number} "
                    f"(termin: {reservation.expires_at:%Y-%m-%d %H:%M})"
                )
                count += 1
                continue
            if expire_reservation(reservation):
                count += 1
                self.stdout.write(
                    self.style.WARNING(
                        f"Odrzucono nieopłaconą rezerwację {reservation.confirmation_number}."
                    )
                )
        self.stdout.write(self.style.SUCCESS(f"Przetworzono rezerwacji: {count}."))
