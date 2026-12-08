import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import __version__
from app.api.router import router
from app.core.config import settings
from app.core.logging import configure_logging
from app.db.session import async_session_factory
from app.pipeline.persistence import fail_interrupted_processing

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    configure_logging(settings.log_level)
    await _recover_interrupted_processing()
    logger.info("application started environment=%s", settings.environment)
    yield
    logger.info("application stopped")


async def _recover_interrupted_processing() -> None:
    try:
        interrupted_ids = await fail_interrupted_processing(async_session_factory)
    except Exception:
        # Recovery is best-effort: the API should still start if the database is
        # briefly unavailable or migrations have not been applied yet.
        logger.exception("interrupted book recovery failed")
        return
    if interrupted_ids:
        logger.warning(
            "marked interrupted processing books as failed count=%d novel_ids=%s",
            len(interrupted_ids),
            interrupted_ids,
        )


def create_app() -> FastAPI:
    application = FastAPI(
        title=settings.app_name,
        version=__version__,
        debug=settings.debug,
        lifespan=lifespan,
    )
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    application.include_router(router)
    return application


app = create_app()
