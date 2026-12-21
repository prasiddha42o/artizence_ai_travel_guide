import hmac

from fastapi import Header, HTTPException

from .config import settings


def require_service_key(x_service_key: str = Header(default="")):
    if not settings.service_key or not hmac.compare_digest(x_service_key, settings.service_key):
        raise HTTPException(status_code=401, detail={"code": "invalid_service_key", "message": "Invalid service key."})
