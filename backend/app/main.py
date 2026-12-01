import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import strings
from app.config import Settings, get_settings
from app.models.loader import load_models
from app.monitor import MonitorService
from app.pipeline import AnalysisPipeline
from app.routes import router


def create_app(settings: Settings | None = None) -> FastAPI:
    resolved = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        bundle = load_models(resolved)
        app.state.settings = resolved
        app.state.models = bundle
        app.state.pipeline = AnalysisPipeline(bundle.detector, bundle.classifier, bundle.segmenter)
        monitor = MonitorService.from_settings(resolved, load_models(resolved))
        app.state.monitor = monitor
        if resolved.monitor_enabled:
            monitor.start()
        try:
            yield
        finally:
            monitor.stop()

    app = FastAPI(title=strings.APP_TITLE, description=strings.APP_DESCRIPTION, lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=resolved.cors_origins,
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(router)
    return app


logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
app = create_app()
