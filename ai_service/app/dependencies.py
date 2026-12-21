from functools import lru_cache

import httpx
import openai

from .config import settings
from .services.mock import MockPlacesClient, MockVlmClient
from .services.places import PlacesClient
from .services.vlm import VlmClient


@lru_cache
def get_vlm():
    if settings.ai_mode == "live":
        client = openai.AsyncOpenAI(
            base_url=settings.vlm_base_url,
            api_key=settings.vlm_api_key,
            timeout=settings.http_timeout,
            max_retries=0,
        )
        return VlmClient(client, settings.vlm_model)
    return MockVlmClient()


@lru_cache
def get_places():
    if settings.ai_mode == "live":
        http = httpx.AsyncClient(timeout=settings.http_timeout)
        return PlacesClient(http, settings.google_places_api_key)
    return MockPlacesClient()
