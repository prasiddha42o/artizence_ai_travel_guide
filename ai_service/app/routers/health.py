from fastapi import APIRouter

from ..config import settings

router = APIRouter()


@router.get("/health")
def health():
    return {"status": "ok", "mode": settings.ai_mode}
