import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    ai_mode: str
    service_key: str
    vlm_base_url: str
    vlm_model: str
    vlm_api_key: str
    google_places_api_key: str
    http_timeout: float


def load_settings():
    return Settings(
        ai_mode=os.environ.get("AI_MODE", "mock").lower(),
        service_key=os.environ.get("AI_SERVICE_KEY", ""),
        vlm_base_url=os.environ.get("VLM_BASE_URL", ""),
        vlm_model=os.environ.get("VLM_MODEL", "Qwen/Qwen2.5-VL-3B-Instruct"),
        vlm_api_key=os.environ.get("VLM_API_KEY", "EMPTY"),
        google_places_api_key=os.environ.get("GOOGLE_PLACES_API_KEY", ""),
        http_timeout=float(os.environ.get("AI_HTTP_TIMEOUT", "25")),
    )


settings = load_settings()
