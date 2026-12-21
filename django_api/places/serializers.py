from PIL import Image
from rest_framework import serializers

from .models import Identification, Place

MAX_IMAGE_BYTES = 10 * 1024 * 1024
ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}


class PlaceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Place
        fields = [
            "id",
            "google_place_id",
            "name",
            "address",
            "lat",
            "lng",
            "rating",
            "website",
            "opening_hours",
            "history",
            "architecture",
            "significance",
            "visitor_info",
            "facts",
            "updated_at",
        ]


class PlaceSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = Place
        fields = ["id", "name", "address", "lat", "lng"]


class IdentifyRequestSerializer(serializers.Serializer):
    image = serializers.ImageField()

    def validate_image(self, image):
        if image.size > MAX_IMAGE_BYTES:
            raise serializers.ValidationError("Image must be 10 MB or smaller.")
        image_format = getattr(getattr(image, "image", None), "format", None)
        if image_format is None:
            image.seek(0)
            image_format = Image.open(image).format
            image.seek(0)
        if image_format not in ALLOWED_FORMATS:
            raise serializers.ValidationError("Image must be JPG, PNG or WEBP.")
        return image


class ConfirmSerializer(serializers.Serializer):
    google_place_id = serializers.CharField(max_length=255)


class IdentificationSerializer(serializers.ModelSerializer):
    place = PlaceSerializer(read_only=True)

    class Meta:
        model = Identification
        fields = ["id", "status", "confidence", "vlm_guess", "image", "place", "candidates", "created_at"]


class HistorySerializer(serializers.ModelSerializer):
    place = PlaceSummarySerializer(read_only=True)

    class Meta:
        model = Identification
        fields = ["id", "status", "confidence", "image", "place", "created_at"]
