from fastapi import FastAPI

from .errors import register_error_handlers
from .routers import health

app = FastAPI(title="AI Travel Guide - internal AI service", docs_url=None, redoc_url=None)
register_error_handlers(app)
app.include_router(health.router)
