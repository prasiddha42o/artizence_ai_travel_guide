import dataclasses
import io

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app import security
from app.dependencies import get_places, get_vlm
from app.main import app
from app.services.mock import MockPlacesClient, MockVlmClient

SERVICE_KEY = "test-service-key"


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(security, "settings", dataclasses.replace(security.settings, service_key=SERVICE_KEY))
    app.dependency_overrides[get_vlm] = MockVlmClient
    app.dependency_overrides[get_places] = MockPlacesClient
    with TestClient(app) as test_client:
        test_client.headers["X-Service-Key"] = SERVICE_KEY
        yield test_client
    app.dependency_overrides.clear()


def make_jpeg(color=(200, 180, 150), size=(1600, 1200), exif=None):
    buffer = io.BytesIO()
    image = Image.new("RGB", size, color)
    image.save(buffer, "JPEG", **({"exif": exif} if exif is not None else {}))
    return buffer.getvalue()
