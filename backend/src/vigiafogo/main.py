import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from vigiafogo.adapters.inbound.http.errors import register_error_handlers
from vigiafogo.adapters.inbound.http.routes import auth, collaborators, farms, health, plans
from vigiafogo.config.container import build_container
from vigiafogo.config.settings import Settings, get_settings


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    logging.basicConfig(level=settings.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.container = build_container(settings)
        yield
        app.state.container.close()

    app = FastAPI(title="Vigia Fogo API", version="0.1.0", lifespan=lifespan)
    origins = [o.strip() for o in settings.cors_origins.split(",") if o.strip()]
    if settings.environment == "production" and "*" in origins:
        origins = []  # em produção, só domínios explícitos
    if origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=origins,
            allow_methods=["*"],
            allow_headers=["Authorization", "Content-Type"],
        )
    register_error_handlers(app)
    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(plans.router)
    app.include_router(farms.router)
    app.include_router(collaborators.router)
    return app


app = create_app()
