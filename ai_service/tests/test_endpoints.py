import pytest

from .conftest import make_jpeg


def identify(client, data):
    return client.post("/ai/identify", files={"image": ("photo.jpg", data, "image/jpeg")})


def test_health_needs_no_key(client):
    response = client.get("/health", headers={"X-Service-Key": ""})

    assert response.status_code == 200
    assert response.json()["status"] == "ok"


@pytest.mark.parametrize("key", ["", "wrong-key"])
def test_rejects_missing_or_wrong_service_key(client, key):
    response = client.post("/ai/chat", json={}, headers={"X-Service-Key": key})

    assert response.status_code == 401
    assert response.json() == {"error": {"code": "invalid_service_key", "message": "Invalid service key."}}


def test_identify_matched_in_mock_mode(client):
    response = identify(client, make_jpeg())

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "matched"
    assert body["guess"]["name"] == "Swayambhunath"
    assert body["place"]["google_place_id"] == "mock_swayambhunath"
    assert body["place"]["lat"] is not None


def test_identify_dark_photo_needs_confirmation(client):
    body = identify(client, make_jpeg(color=(5, 5, 5))).json()

    assert body["status"] == "needs_confirm"
    assert body["place"] is None
    assert len(body["candidates"]) == 3


def test_identify_rejects_non_image(client):
    response = identify(client, b"not an image")

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_image"


def test_place_details_returns_sections_and_facts(client):
    response = client.post("/ai/place-details", json={"google_place_id": "mock_swayambhunath"})

    assert response.status_code == 200
    content = response.json()["content"]
    assert set(content) == {"history", "architecture", "significance", "visitor_info", "facts"}
    assert 4 <= len(content["facts"]) <= 5


def test_place_details_unknown_place(client):
    response = client.post("/ai/place-details", json={"google_place_id": "unknown"})

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "place_not_found"


def test_chat_returns_answer(client):
    payload = {
        "place": {"name": "Swayambhunath"},
        "history": [{"role": "user", "content": "Hi"}, {"role": "assistant", "content": "Hello"}],
        "question": "When is it open?",
    }

    response = client.post("/ai/chat", json=payload)

    assert response.status_code == 200
    assert response.json()["answer"]


def test_chat_validation_error_uses_error_shape(client):
    response = client.post("/ai/chat", json={"place": {"name": "X"}})

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"
