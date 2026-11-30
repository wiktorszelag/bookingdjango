"""Migracja zastąpiona przez 0005_views_after_erd_columns.

Widoki SQL są tworzone po zmianie nazw kolumn zgodnie z ERD, dlatego ta
migracja nie wykonuje już żadnych operacji. Zachowujemy ją, aby historia
migracji istniejącej bazy deweloperskiej pozostała spójna.
"""

from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("reservations", "0001_initial"),
        ("payments", "0001_initial"),
        ("hotel", "0001_initial"),
        ("accounts", "0001_initial"),
    ]

    operations = []
