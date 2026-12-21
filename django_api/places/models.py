from django.conf import settings
from django.db import models


class Place(models.Model):
    """One row per Google place, shared by all users. Generated content is cached here."""

    google_place_id = models.CharField(max_length=255, unique=True)
    name = models.CharField(max_length=255)
    address = models.CharField(max_length=500, blank=True)
    lat = models.FloatField(null=True, blank=True)
    lng = models.FloatField(null=True, blank=True)
    rating = models.FloatField(null=True, blank=True)
    website = models.URLField(max_length=500, blank=True)
    opening_hours = models.JSONField(default=list, blank=True)
    history = models.TextField(blank=True)
    architecture = models.TextField(blank=True)
    significance = models.TextField(blank=True)
    visitor_info = models.TextField(blank=True)
    facts = models.JSONField(default=list, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    def has_content(self):
        return bool(self.history and self.facts)

    def __str__(self):
        return self.name


class Identification(models.Model):
    class Status(models.TextChoices):
        MATCHED = "matched", "Matched"
        NEEDS_CONFIRM = "needs_confirm", "Needs confirmation"
        FAILED = "failed", "Failed"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="identifications")
    place = models.ForeignKey(Place, on_delete=models.SET_NULL, null=True, blank=True, related_name="identifications")
    image = models.ImageField(upload_to="identifications/%Y/%m/%d/")
    vlm_guess = models.JSONField(default=dict, blank=True)
    confidence = models.FloatField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices)
    candidates = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["user", "created_at"])]

    def __str__(self):
        return f"{self.user} - {self.status}"
