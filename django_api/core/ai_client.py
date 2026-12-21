"""HTTP client for the internal ai_service. Only Django talks to it."""

import logging

import httpx
from django.conf import settings
from rest_framework import status

from .exceptions import ApiError

logger = logging.getLogger(__name__)


def _unavailable():
    return ApiError(
        "ai_unavailable",
        "The AI service is unavailable. Please try again later.",
        status.HTTP_503_SERVICE_UNAVAILABLE,
    )


def _post(path, **kwargs):
    url = settings.AI_SERVICE_URL.rstrip("/") + path
    headers = {"X-Service-Key": settings.AI_SERVICE_KEY}
    try:
        response = httpx.post(url, headers=headers, timeout=settings.AI_SERVICE_TIMEOUT, **kwargs)
    except httpx.HTTPError as exc:
        logger.error("ai_service %s failed: %s", path, exc)
        raise _unavailable()

    if response.status_code >= 500:
        logger.error("ai_service %s returned %s: %s", path, response.status_code, response.text[:500])
        raise _unavailable()
    if response.status_code >= 400:
        error = _read_error(response)
        raise ApiError(error.get("code", "ai_error"), error.get("message", "AI request failed."), response.status_code)
    return response.json()


def _read_error(response):
    try:
        return response.json().get("error", {})
    except ValueError:
        return {}


def identify(image_bytes, filename, content_type):
    return _post("/ai/identify", files={"image": (filename, image_bytes, content_type)})


def place_details(google_place_id):
    return _post("/ai/place-details", json={"google_place_id": google_place_id})


def chat(place, history, question):
    return _post("/ai/chat", json={"place": place, "history": history, "question": question})
