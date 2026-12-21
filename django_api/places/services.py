from billing.quota import check_scan_quota
from core import ai_client
from core.exceptions import ApiError

from .models import Identification, Place

BASIC_FIELDS = ["name", "address", "lat", "lng", "rating"]
DETAIL_FIELDS = ["website", "opening_hours"]
CONTENT_FIELDS = ["history", "architecture", "significance", "visitor_info", "facts"]


def upsert_place(info):
    """Create or update a Place from ai_service place data. Generated content is never touched here."""
    defaults = {field: info.get(field) for field in BASIC_FIELDS}
    defaults["name"] = defaults["name"] or info["google_place_id"]
    defaults["address"] = defaults["address"] or ""
    for field in DETAIL_FIELDS:
        if info.get(field):
            defaults[field] = info[field]
    place, _ = Place.objects.update_or_create(google_place_id=info["google_place_id"], defaults=defaults)
    return place


def ensure_place_content(place):
    """Generate content once per place. Later scans of the same place reuse it."""
    if place.has_content():
        return place

    data = ai_client.place_details(place.google_place_id)
    info, content = data["place"], data["content"]
    for field in BASIC_FIELDS + DETAIL_FIELDS:
        if info.get(field) not in (None, "", []):
            setattr(place, field, info[field])
    for field in CONTENT_FIELDS:
        setattr(place, field, content[field])
    place.save()
    return place


def identify(user, image):
    check_scan_quota(user)

    image.seek(0)
    result = ai_client.identify(image.read(), image.name, image.content_type)
    image.seek(0)

    place = None
    if result["status"] == Identification.Status.MATCHED:
        place = ensure_place_content(upsert_place(result["place"]))

    guess = result.get("guess") or {}
    return Identification.objects.create(
        user=user,
        place=place,
        image=image,
        vlm_guess=guess,
        confidence=guess.get("confidence"),
        status=result["status"],
        candidates=result.get("candidates", []),
    )


def confirm(identification, google_place_id):
    if identification.status != Identification.Status.NEEDS_CONFIRM:
        raise ApiError("not_confirmable", "This identification does not need confirmation.")

    candidate = next((c for c in identification.candidates if c["google_place_id"] == google_place_id), None)
    if candidate is None:
        raise ApiError("invalid_candidate", "google_place_id must be one of the returned candidates.")

    place = ensure_place_content(upsert_place(candidate))
    identification.place = place
    identification.status = Identification.Status.MATCHED
    identification.save(update_fields=["place", "status"])
    return identification
