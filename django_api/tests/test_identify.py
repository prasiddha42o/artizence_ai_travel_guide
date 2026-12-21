import httpx
import pytest

from billing.models import Plan
from places.models import Identification, Place

from .conftest import make_image

pytestmark = pytest.mark.django_db

IDENTIFY_URL = "/api/v1/identify"

SWAYAMBHU = {
    "google_place_id": "gp_swayambhu",
    "name": "Swayambhunath",
    "address": "Kathmandu, Nepal",
    "lat": 27.7149,
    "lng": 85.2904,
    "rating": 4.7,
    "website": "",
    "opening_hours": [],
}
BOUDHA = {**SWAYAMBHU, "google_place_id": "gp_boudha", "name": "Boudhanath Stupa", "lat": 27.72, "lng": 85.36}
GUESS = {"name": "Swayambhunath", "city": "Kathmandu", "country": "Nepal", "confidence": 0.92}
CONTENT = {
    "history": "Old stupa.",
    "architecture": "White dome.",
    "significance": "Sacred site.",
    "visitor_info": "Go early.",
    "facts": ["one", "two", "three", "four"],
}


def matched_response(place=SWAYAMBHU):
    return {"status": "matched", "guess": GUESS, "place": place, "candidates": [place, BOUDHA]}


def needs_confirm_response():
    return {"status": "needs_confirm", "guess": {**GUESS, "confidence": 0.4}, "place": None, "candidates": [SWAYAMBHU, BOUDHA]}


def place_details_response(place=SWAYAMBHU):
    return {"place": {**place, "website": "https://example.org"}, "content": CONTENT}


def upload(client):
    return client.post(IDENTIFY_URL, {"image": make_image()}, format="multipart")


def test_matched_identification_returns_place_details(auth_api, fake_ai):
    fake_ai.set("/ai/identify", matched_response())
    fake_ai.set("/ai/place-details", place_details_response())

    response = upload(auth_api)

    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "matched"
    assert body["place"]["name"] == "Swayambhunath"
    assert body["place"]["lat"] == 27.7149
    assert body["place"]["facts"] == CONTENT["facts"]
    assert body["place"]["website"] == "https://example.org"
    assert fake_ai.calls[0]["headers"]["X-Service-Key"] == "test-key"


def test_second_scan_of_same_place_uses_cached_content(auth_api, fake_ai):
    fake_ai.set("/ai/identify", matched_response())
    fake_ai.set("/ai/place-details", place_details_response())

    upload(auth_api)
    upload(auth_api)

    assert fake_ai.paths() == ["/ai/identify", "/ai/place-details", "/ai/identify"]
    assert Place.objects.count() == 1
    assert Identification.objects.count() == 2


def test_low_confidence_returns_candidates_then_confirm(auth_api, fake_ai):
    fake_ai.set("/ai/identify", needs_confirm_response())
    fake_ai.set("/ai/place-details", place_details_response(BOUDHA))

    response = upload(auth_api)
    body = response.json()
    assert body["status"] == "needs_confirm"
    assert body["place"] is None
    assert [c["google_place_id"] for c in body["candidates"]] == ["gp_swayambhu", "gp_boudha"]

    confirm_url = f"/api/v1/identify/{body['id']}/confirm"
    response = auth_api.post(confirm_url, {"google_place_id": "gp_boudha"}, format="json")

    assert response.status_code == 200
    assert response.json()["status"] == "matched"
    assert response.json()["place"]["name"] == "Boudhanath Stupa"

    again = auth_api.post(confirm_url, {"google_place_id": "gp_boudha"}, format="json")
    assert again.json()["error"]["code"] == "not_confirmable"


def test_confirm_rejects_id_that_is_not_a_candidate(auth_api, fake_ai):
    fake_ai.set("/ai/identify", needs_confirm_response())
    identification_id = upload(auth_api).json()["id"]

    response = auth_api.post(
        f"/api/v1/identify/{identification_id}/confirm", {"google_place_id": "gp_other"}, format="json"
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_candidate"


def test_failed_identification_is_saved(auth_api, fake_ai):
    fake_ai.set("/ai/identify", {"status": "failed", "guess": None, "place": None, "candidates": []})

    response = upload(auth_api)

    assert response.status_code == 201
    assert response.json()["status"] == "failed"
    assert Identification.objects.get().status == "failed"


@pytest.mark.parametrize(
    "kwargs",
    [
        {"error": httpx.ConnectError("refused")},
        {"error": httpx.ReadTimeout("timed out")},
        {"status": 502, "body": {"error": {"code": "vlm_invalid_output", "message": "bad"}}},
    ],
)
def test_ai_service_down_returns_503_and_saves_nothing(auth_api, fake_ai, kwargs):
    fake_ai.set("/ai/identify", **kwargs)

    response = upload(auth_api)

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "ai_unavailable"
    assert Identification.objects.count() == 0


def test_daily_scan_quota(auth_api, fake_ai):
    fake_ai.set("/ai/identify", matched_response())
    fake_ai.set("/ai/place-details", place_details_response())
    limit = Plan.objects.get(name="free").daily_scan_limit

    for _ in range(limit):
        assert upload(auth_api).status_code == 201
    response = upload(auth_api)

    assert response.status_code == 429
    assert response.json()["error"]["code"] == "quota_exceeded"


def test_rejects_non_image_and_unsupported_format(auth_api, fake_ai):
    gif = auth_api.post(IDENTIFY_URL, {"image": make_image(image_format="GIF", name="a.gif")}, format="multipart")
    missing = auth_api.post(IDENTIFY_URL, {}, format="multipart")

    assert gif.status_code == 400
    assert missing.json()["error"]["code"] == "validation_error"
    assert fake_ai.calls == []


def test_users_only_see_their_own_identifications(auth_api, other_api, fake_ai):
    fake_ai.set("/ai/identify", needs_confirm_response())
    identification_id = upload(auth_api).json()["id"]

    confirm = other_api.post(
        f"/api/v1/identify/{identification_id}/confirm", {"google_place_id": "gp_boudha"}, format="json"
    )

    assert confirm.status_code == 404
    assert confirm.json()["error"]["code"] == "not_found"
    assert other_api.get("/api/v1/history").json()["count"] == 0
    assert auth_api.get("/api/v1/history").json()["count"] == 1


def test_place_detail(auth_api):
    place = Place.objects.create(google_place_id="gp_1", name="Patan Durbar Square", facts=["a", "b", "c", "d"])

    assert auth_api.get(f"/api/v1/places/{place.id}").json()["name"] == "Patan Durbar Square"
    assert auth_api.get("/api/v1/places/9999").status_code == 404


def test_identify_requires_auth(api):
    assert api.post(IDENTIFY_URL, {"image": make_image()}, format="multipart").status_code == 401
