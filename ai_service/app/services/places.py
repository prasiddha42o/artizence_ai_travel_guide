import logging

import httpx

from ..errors import ServiceError
from ..schemas import PlaceInfo

logger = logging.getLogger(__name__)

BASE_URL = "https://places.googleapis.com/v1"
SEARCH_FIELDS = "places.id,places.displayName,places.formattedAddress,places.location,places.rating"
DETAILS_FIELDS = "id,displayName,formattedAddress,location,rating,websiteUri,regularOpeningHours.weekdayDescriptions"
BIAS_RADIUS_METERS = 5000.0


def to_place_info(data: dict) -> PlaceInfo:
    location = data.get("location") or {}
    return PlaceInfo(
        google_place_id=data["id"],
        name=(data.get("displayName") or {}).get("text", ""),
        address=data.get("formattedAddress", ""),
        lat=location.get("latitude"),
        lng=location.get("longitude"),
        rating=data.get("rating"),
        website=data.get("websiteUri", ""),
        opening_hours=(data.get("regularOpeningHours") or {}).get("weekdayDescriptions", []),
    )


class PlacesClient:
    """Google Places API (New): Text Search and Place Details."""

    def __init__(self, http: httpx.AsyncClient, api_key: str):
        self.http = http
        self.api_key = api_key

    async def text_search(self, query: str, gps: tuple[float, float] | None = None, limit: int = 3) -> list[PlaceInfo]:
        body = {"textQuery": query, "maxResultCount": limit}
        if gps:
            body["locationBias"] = {
                "circle": {"center": {"latitude": gps[0], "longitude": gps[1]}, "radius": BIAS_RADIUS_METERS}
            }
        data = await self._request("POST", "/places:searchText", SEARCH_FIELDS, json=body)
        return [to_place_info(item) for item in data.get("places", [])]

    async def details(self, place_id: str) -> PlaceInfo:
        data = await self._request("GET", f"/places/{place_id}", DETAILS_FIELDS)
        return to_place_info(data)

    async def _request(self, method, path, field_mask, json=None):
        if not self.api_key:
            raise ServiceError("places_not_configured", "GOOGLE_PLACES_API_KEY is not set.", 503)
        headers = {"X-Goog-Api-Key": self.api_key, "X-Goog-FieldMask": field_mask}
        try:
            response = await self.http.request(method, BASE_URL + path, headers=headers, json=json)
        except httpx.HTTPError as exc:
            logger.error("Google Places request failed: %s", exc)
            raise ServiceError("places_unavailable", "Google Places is not reachable.", 503)

        if response.status_code == 404:
            raise ServiceError("place_not_found", "Place not found.", 404)
        if response.status_code >= 400:
            logger.error("Google Places error %s: %s", response.status_code, response.text[:500])
            raise ServiceError("places_error", "Google Places returned an error.", 502)
        return response.json()
