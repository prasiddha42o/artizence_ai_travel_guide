import asyncio
import io
import json

import httpx
import openai
import pytest
from PIL import Image

from app.errors import ServiceError
from app.schemas import ChatMessage, ChatPlace, ChatRequest, VlmGuess
from app.services import pipeline
from app.services.image import preprocess
from app.services.mock import MockPlacesClient
from app.services.places import PlacesClient
from app.services.vlm import VlmClient

from .conftest import make_jpeg

VALID_GUESS = '{"name": "Taj Mahal", "city": "Agra", "country": "India", "confidence": 0.9}'


def fake_vlm(replies):
    """VlmClient backed by a fake OpenAI-compatible server returning the given replies in order."""
    replies = iter(replies)
    requests = []

    def handler(request):
        requests.append(json.loads(request.content))
        content = next(replies)
        return httpx.Response(
            200,
            json={
                "id": "x",
                "object": "chat.completion",
                "created": 0,
                "model": "qwen",
                "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": content}}],
            },
        )

    client = openai.AsyncOpenAI(
        base_url="http://vlm.test/v1",
        api_key="x",
        max_retries=0,
        http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
    )
    return VlmClient(client, "qwen"), requests


def test_invalid_vlm_json_is_retried_once():
    vlm, requests = fake_vlm(["Sure! It is the Taj Mahal.", VALID_GUESS])

    guess = asyncio.run(vlm.identify(make_jpeg()))

    assert guess.name == "Taj Mahal"
    assert len(requests) == 2
    assert "not valid JSON" in requests[1]["messages"][-1]["content"]


def test_two_invalid_replies_raise_service_error():
    vlm, requests = fake_vlm(["nope", '{"name": "Taj Mahal"}'])

    with pytest.raises(ServiceError) as error:
        asyncio.run(vlm.identify(make_jpeg()))

    assert error.value.code == "vlm_invalid_output"
    assert len(requests) == 2


def test_json_inside_code_fence_is_accepted():
    vlm, requests = fake_vlm([f"```json\n{VALID_GUESS}\n```"])

    assert asyncio.run(vlm.identify(make_jpeg())).city == "Agra"
    assert len(requests) == 1


def test_chat_sends_place_prompt_and_history():
    vlm, requests = fake_vlm(["It opens at 6 am."])
    request = ChatRequest(
        place=ChatPlace(name="Taj Mahal", history="Built in the 17th century."),
        history=[ChatMessage(role="user", content=f"m{i}") for i in range(12)],
        question="When does it open?",
    )

    answer = asyncio.run(pipeline.chat(request, vlm))

    messages = requests[0]["messages"]
    assert answer == "It opens at 6 am."
    assert messages[0]["role"] == "system" and "Taj Mahal" in messages[0]["content"]
    assert [m["content"] for m in messages[1:-1]] == [f"m{i}" for i in range(2, 12)]
    assert messages[-1]["content"] == "When does it open?"


class EmptyGuessVlm:
    async def identify(self, image_jpeg):
        return VlmGuess(name="", city="", country="", confidence=0)


def test_unrecognised_photo_is_failed_without_places_search():
    result = asyncio.run(pipeline.identify(make_jpeg(), EmptyGuessVlm(), places=None))

    assert result.status == "failed"


def test_preprocess_resizes_and_reads_exif_gps():
    image = Image.new("RGB", (3000, 1000))
    exif = image.getexif()
    exif.get_ifd(0x8825).update({1: "N", 2: (27.0, 42.0, 53.64), 3: "E", 4: (85.0, 17.0, 25.44)})
    buffer = io.BytesIO()
    image.save(buffer, "JPEG", exif=exif)

    jpeg, gps = preprocess(buffer.getvalue())

    assert Image.open(io.BytesIO(jpeg)).size == (1024, 341)
    assert gps == pytest.approx((27.7149, 85.2904), abs=1e-4)


def test_places_text_search_uses_location_bias():
    seen = {}

    def handler(request):
        seen["body"] = json.loads(request.content)
        seen["key"] = request.headers["X-Goog-Api-Key"]
        return httpx.Response(
            200,
            json={"places": [{"id": "ChIJ1", "displayName": {"text": "Taj Mahal"}, "location": {"latitude": 27.17, "longitude": 78.04}}]},
        )

    places = PlacesClient(httpx.AsyncClient(transport=httpx.MockTransport(handler)), "google-key")

    results = asyncio.run(places.text_search("Taj Mahal Agra India", gps=(27.1, 78.0)))

    assert results[0].google_place_id == "ChIJ1"
    assert results[0].lat == 27.17
    assert seen["key"] == "google-key"
    assert seen["body"]["locationBias"]["circle"]["center"] == {"latitude": 27.1, "longitude": 78.0}


def test_places_details_maps_website_and_hours():
    def handler(request):
        return httpx.Response(
            200,
            json={
                "id": "ChIJ1",
                "displayName": {"text": "Taj Mahal"},
                "websiteUri": "https://example.org",
                "regularOpeningHours": {"weekdayDescriptions": ["Monday: 6 AM - 6 PM"]},
            },
        )

    places = PlacesClient(httpx.AsyncClient(transport=httpx.MockTransport(handler)), "google-key")

    place = asyncio.run(places.details("ChIJ1"))

    assert place.website == "https://example.org"
    assert place.opening_hours == ["Monday: 6 AM - 6 PM"]


def test_low_confidence_returns_top_three_candidates():
    class LowConfidenceVlm:
        async def identify(self, image_jpeg):
            return VlmGuess(name="Swayambhunath", city="Kathmandu", country="Nepal", confidence=0.59)

    result = asyncio.run(pipeline.identify(make_jpeg(), LowConfidenceVlm(), MockPlacesClient()))

    assert result.status == "needs_confirm"
    assert len(result.candidates) == 3
