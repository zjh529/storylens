from fastapi import APIRouter

from app.api.books import router as books_router
from app.api.chapters import router as chapters_router
from app.api.characters import router as characters_router
from app.api.events import router as events_router
from app.api.health import router as health_router
from app.api.relationships import router as relationships_router
from app.core.config import settings

router = APIRouter()
router.include_router(health_router)
router.include_router(books_router, prefix=settings.api_prefix)
router.include_router(chapters_router, prefix=settings.api_prefix)
router.include_router(characters_router, prefix=settings.api_prefix)
router.include_router(events_router, prefix=settings.api_prefix)
router.include_router(relationships_router, prefix=settings.api_prefix)
