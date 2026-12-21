from django.contrib import admin

from .models import Identification, Place


@admin.register(Place)
class PlaceAdmin(admin.ModelAdmin):
    list_display = ["name", "google_place_id", "rating", "updated_at"]
    search_fields = ["name", "google_place_id", "address"]


@admin.register(Identification)
class IdentificationAdmin(admin.ModelAdmin):
    list_display = ["id", "user", "place", "status", "confidence", "created_at"]
    list_filter = ["status"]
    search_fields = ["user__email", "place__name"]
    raw_id_fields = ["user", "place"]
