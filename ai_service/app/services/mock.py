"""Deterministic stand-ins for the VLM and Google Places, used when AI_MODE=mock.

Any normal photo is identified as Swayambhunath with high confidence.
A very dark photo (average brightness below 40) gets low confidence,
so the needs_confirm flow can be tried without a GPU.
"""

import io

from PIL import Image, ImageStat

from ..errors import ServiceError
from ..schemas import ChatMessage, PlaceContent, PlaceInfo, VlmGuess

DARK_IMAGE_BRIGHTNESS = 40

PLACES = {
    "mock_swayambhunath": PlaceInfo(
        google_place_id="mock_swayambhunath",
        name="Swayambhunath",
        address="Swayambhu, Kathmandu 44600, Nepal",
        lat=27.7149,
        lng=85.2904,
        rating=4.7,
        website="https://swayambhu.org",
        opening_hours=["Monday: Open 24 hours", "Tuesday: Open 24 hours", "Wednesday: Open 24 hours",
                       "Thursday: Open 24 hours", "Friday: Open 24 hours", "Saturday: Open 24 hours",
                       "Sunday: Open 24 hours"],
    ),
    "mock_boudhanath": PlaceInfo(
        google_place_id="mock_boudhanath",
        name="Boudhanath Stupa",
        address="Boudha, Kathmandu 44600, Nepal",
        lat=27.7215,
        lng=85.3620,
        rating=4.8,
    ),
    "mock_pashupatinath": PlaceInfo(
        google_place_id="mock_pashupatinath",
        name="Pashupatinath Temple",
        address="Pashupati Nath Road, Kathmandu 44600, Nepal",
        lat=27.7105,
        lng=85.3487,
        rating=4.7,
    ),
}

CONTENT = {
    "mock_swayambhunath": PlaceContent(
        history="Swayambhunath is one of the oldest religious sites in the Kathmandu Valley. "
        "Inscriptions date work on the stupa to at least the 5th century, and legend says the hill "
        "rose from a lake that once filled the valley.",
        architecture="A white dome stands on the hilltop, topped by a gilded square tower painted with "
        "the eyes of the Buddha on all four sides. Thirteen tiers above the eyes represent the stages "
        "to enlightenment. Smaller shrines and chaityas surround the main stupa.",
        significance="The site is sacred to both Buddhists and Hindus and is part of the Kathmandu Valley "
        "UNESCO World Heritage Site. It is a daily place of worship, not only a monument.",
        visitor_info="Open all day. Early morning is quieter and has the clearest valley views. "
        "Walk clockwise around the stupa, dress modestly, and keep food away from the monkeys.",
        facts=[
            "It is often called the Monkey Temple because of the monkeys living on the hill.",
            "The eastern stairway has 365 steps.",
            "The symbol between the Buddha's eyes is the Nepali numeral one, a sign of unity.",
            "It was listed as a UNESCO World Heritage Site in 1979.",
        ],
    ),
}


def _generic_content(place: PlaceInfo) -> PlaceContent:
    return PlaceContent(
        history=f"{place.name} is a well known landmark in the Kathmandu Valley with a long religious history.",
        architecture=f"{place.name} follows traditional Newar and Himalayan building styles.",
        significance=f"{place.name} is an important place of worship and part of Nepal's cultural heritage.",
        visitor_info="Visit early in the morning, dress modestly and follow local customs at shrines.",
        facts=[
            f"{place.name} is in Kathmandu, Nepal.",
            "The Kathmandu Valley has seven UNESCO-listed monument zones.",
            "Visitors usually walk clockwise around stupas.",
            "Festivals draw large crowds, so check local calendars before visiting.",
        ],
    )


class MockVlmClient:
    async def identify(self, image_jpeg: bytes) -> VlmGuess:
        brightness = ImageStat.Stat(Image.open(io.BytesIO(image_jpeg)).convert("L")).mean[0]
        confidence = 0.35 if brightness < DARK_IMAGE_BRIGHTNESS else 0.92
        return VlmGuess(name="Swayambhunath", city="Kathmandu", country="Nepal", confidence=confidence)

    async def generate_place_content(self, place: PlaceInfo) -> PlaceContent:
        return CONTENT.get(place.google_place_id) or _generic_content(place)

    async def chat(self, system_prompt: str, history: list[ChatMessage], question: str) -> str:
        return (
            "This is a mock answer. In live mode the model answers from the place record. "
            f'You asked: "{question}"'
        )


class MockPlacesClient:
    async def text_search(self, query: str, gps=None, limit: int = 3) -> list[PlaceInfo]:
        return list(PLACES.values())[:limit]

    async def details(self, place_id: str) -> PlaceInfo:
        if place_id not in PLACES:
            raise ServiceError("place_not_found", "Place not found.", 404)
        return PLACES[place_id]
