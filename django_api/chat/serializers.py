from rest_framework import serializers

from places.models import Place
from places.serializers import PlaceSummarySerializer

from .models import ChatMessage, ChatSession


class ChatSessionSerializer(serializers.ModelSerializer):
    place_id = serializers.PrimaryKeyRelatedField(
        source="place",
        queryset=Place.objects.all(),
        write_only=True,
        error_messages={"does_not_exist": "Place not found."},
    )
    place = PlaceSummarySerializer(read_only=True)
    title = serializers.CharField(max_length=255, required=False)

    class Meta:
        model = ChatSession
        fields = ["id", "place_id", "place", "title", "created_at"]

    def create(self, validated_data):
        validated_data.setdefault("title", f"About {validated_data['place'].name}")
        return super().create(validated_data)


class ChatMessageSerializer(serializers.ModelSerializer):
    class Meta:
        model = ChatMessage
        fields = ["id", "role", "content", "created_at"]


class SendMessageSerializer(serializers.Serializer):
    content = serializers.CharField(max_length=2000, trim_whitespace=True)
