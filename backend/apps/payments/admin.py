"""Panel administracyjny płatności."""

from django.contrib import admin

from .models import Payment


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = (
        "transaction_id",
        "reservation",
        "amount",
        "currency",
        "method",
        "status",
        "paid_at",
        "created_at",
    )
    list_filter = ("status", "method", "currency")
    search_fields = ("transaction_id", "reservation__code", "reservation__client__last_name")
    date_hierarchy = "created_at"
    list_select_related = ("reservation",)
    readonly_fields = ("transaction_id", "created_at", "updated_at", "session_token")
