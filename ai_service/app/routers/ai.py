from fastapi import APIRouter, Depends, File, UploadFile

from ..dependencies import get_places, get_vlm
from ..errors import ServiceError
from ..schemas import ChatRequest, ChatResponse, IdentifyResponse, PlaceDetailsRequest, PlaceDetailsResponse
from ..security import require_service_key
from ..services import pipeline

MAX_IMAGE_BYTES = 10 * 1024 * 1024

router = APIRouter(prefix="/ai", dependencies=[Depends(require_service_key)])


@router.post("/identify", response_model=IdentifyResponse)
async def identify(image: UploadFile = File(...), vlm=Depends(get_vlm), places=Depends(get_places)):
    data = await image.read(MAX_IMAGE_BYTES + 1)
    if len(data) > MAX_IMAGE_BYTES:
        raise ServiceError("image_too_large", "Image must be 10 MB or smaller.", 413)
    return await pipeline.identify(data, vlm, places)


@router.post("/place-details", response_model=PlaceDetailsResponse)
async def place_details(body: PlaceDetailsRequest, vlm=Depends(get_vlm), places=Depends(get_places)):
    return await pipeline.place_details(body.google_place_id, vlm, places)


@router.post("/chat", response_model=ChatResponse)
async def chat(body: ChatRequest, vlm=Depends(get_vlm)):
    return ChatResponse(answer=await pipeline.chat(body, vlm))
