from typing import Literal

from pydantic import BaseModel, Field, field_validator


class VlmGuess(BaseModel):
    name: str
    city: str = ""
    country: str = ""
    confidence: float = Field(ge=0, le=1)


class PlaceInfo(BaseModel):
    google_place_id: str
    name: str
    address: str = ""
    lat: float | None = None
    lng: float | None = None
    rating: float | None = None
    website: str = ""
    opening_hours: list[str] = []


class PlaceContent(BaseModel):
    history: str
    architecture: str
    significance: str
    visitor_info: str
    facts: list[str] = Field(min_length=4, max_length=5)

    @field_validator("history", "architecture", "significance", "visitor_info")
    @classmethod
    def not_blank(cls, value):
        if not value.strip():
            raise ValueError("must not be empty")
        return value.strip()


class IdentifyResponse(BaseModel):
    status: Literal["matched", "needs_confirm", "failed"]
    guess: VlmGuess | None = None
    place: PlaceInfo | None = None
    candidates: list[PlaceInfo] = []


class PlaceDetailsRequest(BaseModel):
    google_place_id: str = Field(min_length=1)


class PlaceDetailsResponse(BaseModel):
    place: PlaceInfo
    content: PlaceContent


class ChatPlace(BaseModel):
    name: str
    address: str = ""
    history: str = ""
    architecture: str = ""
    significance: str = ""
    visitor_info: str = ""
    facts: list[str] = []
    opening_hours: list[str] = []
    website: str = ""


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class ChatRequest(BaseModel):
    place: ChatPlace
    history: list[ChatMessage] = []
    question: str = Field(min_length=1, max_length=2000)


class ChatResponse(BaseModel):
    answer: str
