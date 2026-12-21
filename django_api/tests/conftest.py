import io

import httpx
import pytest
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image
from rest_framework.test import APIClient

from accounts.models import User


@pytest.fixture(autouse=True)
def clear_cache():
    cache.clear()


@pytest.fixture
def api():
    return APIClient()


@pytest.fixture
def user(db):
    return User.objects.create_user("traveller@example.com", is_verified=True)


@pytest.fixture
def auth_api(user):
    client = APIClient()
    client.force_authenticate(user)
    return client


@pytest.fixture
def other_api(db):
    client = APIClient()
    client.force_authenticate(User.objects.create_user("other@example.com", is_verified=True))
    return client


def make_image(color=(200, 180, 150), image_format="JPEG", name="photo.jpg"):
    buffer = io.BytesIO()
    Image.new("RGB", (64, 48), color).save(buffer, image_format)
    return SimpleUploadedFile(name, buffer.getvalue(), content_type=f"image/{image_format.lower()}")


class FakeAiService:
    """Stands in for httpx.post in core.ai_client. Set responses per path."""

    def __init__(self):
        self.responses = {}
        self.calls = []

    def set(self, path, body=None, status=200, error=None):
        self.responses[path] = (status, body, error)

    def __call__(self, url, headers=None, timeout=None, **kwargs):
        path = url.split("ai-service.test", 1)[1]
        self.calls.append({"path": path, "headers": headers, **kwargs})
        status, body, error = self.responses[path]
        if error:
            raise error
        return httpx.Response(status, json=body)

    def paths(self):
        return [call["path"] for call in self.calls]


@pytest.fixture
def fake_ai(monkeypatch):
    fake = FakeAiService()
    monkeypatch.setattr("core.ai_client.httpx.post", fake)
    return fake
