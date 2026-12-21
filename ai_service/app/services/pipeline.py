from .. import prompts
from ..schemas import ChatRequest, IdentifyResponse, PlaceDetailsResponse
from .image import preprocess

MIN_CONFIDENCE = 0.6


async def identify(image_data: bytes, vlm, places) -> IdentifyResponse:
    """Preprocess, ask the VLM, then verify the guess against Google Places."""
    image_jpeg, gps = preprocess(image_data)
    guess = await vlm.identify(image_jpeg)
    if not guess.name.strip():
        return IdentifyResponse(status="failed", guess=guess)

    query = " ".join(part for part in (guess.name, guess.city, guess.country) if part)
    candidates = await places.text_search(query, gps=gps, limit=3)
    if not candidates:
        return IdentifyResponse(status="failed", guess=guess)

    if guess.confidence >= MIN_CONFIDENCE:
        return IdentifyResponse(status="matched", guess=guess, place=candidates[0], candidates=candidates)
    return IdentifyResponse(status="needs_confirm", guess=guess, candidates=candidates)


async def place_details(place_id: str, vlm, places) -> PlaceDetailsResponse:
    place = await places.details(place_id)
    content = await vlm.generate_place_content(place)
    return PlaceDetailsResponse(place=place, content=content)


async def chat(request: ChatRequest, vlm) -> str:
    place = request.place
    system_prompt = prompts.CHAT_SYSTEM_PROMPT.format(name=place.name, place_json=place.model_dump_json(indent=2))
    history = request.history[-10:]
    return await vlm.chat(system_prompt, history, request.question)
