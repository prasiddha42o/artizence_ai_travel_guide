from rest_framework import serializers

from .models import EmailOTP, UserProfile


class OtpRequestSerializer(serializers.Serializer):
    email = serializers.EmailField()
    purpose = serializers.ChoiceField(choices=EmailOTP.Purpose.choices)

    def validate_email(self, value):
        return value.strip().lower()


class OtpVerifySerializer(OtpRequestSerializer):
    code = serializers.RegexField(r"^\d{6}$", error_messages={"invalid": "Code must be 6 digits."})


class MeSerializer(serializers.ModelSerializer):
    id = serializers.IntegerField(source="user.id", read_only=True)
    email = serializers.EmailField(source="user.email", read_only=True)
    is_verified = serializers.BooleanField(source="user.is_verified", read_only=True)
    created_at = serializers.DateTimeField(source="user.created_at", read_only=True)

    class Meta:
        model = UserProfile
        fields = [
            "id",
            "email",
            "is_verified",
            "created_at",
            "full_name",
            "avatar_url",
            "language",
            "units",
            "notifications_on",
        ]
