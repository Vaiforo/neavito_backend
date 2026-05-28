from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.v1.api import api_router
from app.core.config import settings
from app.core.database import init_db
from app.utils.seed import seed_default_categories




@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    seed_default_categories()
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.project_name,
        version="1.0.0",
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(api_router, prefix=settings.api_v1_prefix)
    app.mount(settings.media_url, StaticFiles(directory=settings.media_root), name="media")

    @app.get("/", tags=["root"])
    def root() -> dict:
        return {
            "name": settings.project_name,
            "docs": "/docs",
            "api_prefix": settings.api_v1_prefix,
            "media_url": settings.media_url,
        }

    return app


app = create_app()
