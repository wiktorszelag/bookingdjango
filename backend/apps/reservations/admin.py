"""Panel administracyjny rezerwacji."""

from django.contrib import admin

from .models import Reservation


@admin.register(Reservation)
class ReservationAdmin(admin.ModelAdmin):
    list_display = (
        "code",
        "client",
        "room",
        "check_in",
        "check_out",
        "guests",
        "total_price",
        "status",
        "created_at",
    )
    list_filter = ("status", "source", "check_in", "check_out")
    search_fields = (
        "code",
        "client__first_name",
        "client__last_name",
        "client__email",
        "room__number",
    )
    date_hierarchy = "check_in"
    autocomplete_fields = ("room",)
    list_select_related = ("client", "room")
    readonly_fields = ("code", "created_at", "updated_at", "checked_in_at", "checked_out_at")
