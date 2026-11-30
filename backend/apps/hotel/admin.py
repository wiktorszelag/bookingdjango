"""Panel administracyjny pokoi."""

from django.contrib import admin

from .models import Room, RoomCategory


@admin.register(RoomCategory)
class RoomCategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "liczba_pokoi")
    search_fields = ("name",)

    @admin.display(description="Liczba pokoi")
    def liczba_pokoi(self, obj):
        return obj.rooms.count()


@admin.register(Room)
class RoomAdmin(admin.ModelAdmin):
    list_display = ("number", "name", "category", "capacity", "price_per_night", "is_active")
    list_filter = ("category", "is_active")
    search_fields = ("number", "name", "description")
    list_editable = ("price_per_night", "is_active")
