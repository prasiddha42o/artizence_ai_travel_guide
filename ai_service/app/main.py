import logging

from fastapi import FastAPI

from .config import settings
from .errors import register_error_handlers
from .routers import ai, health

logging.basicConfig(level=logging.INFO)
logging.getLogger(__name__).info("ai_service starting in %s mode", settings.ai_mode)

app = FastAPI(title="AI Travel Guide - internal AI service", docs_url=None, redoc_url=None)
register_error_handlers(app)
app.include_router(health.router)
app.include_router(ai.router)
