"""FastAPI application entry point."""

import logging
from contextlib import asynccontextmanager
from collections.abc import AsyncIterator

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.app.config import settings
from backend.app.database import initialize_database
from backend.app.routers.auth import router as auth_router
from backend.app.routers.donations import router as donations_router
from backend.app.routers.food_analyzer import router as food_analyzer_router
from backend.app.routers.ngo import router as ngo_router, alias_router as ngo_alias_router
from backend.app.routers.volunteer import router as volunteer_router
from backend.app.routers.platform import public_router, admin_router


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

FRONTEND_ORIGINS = [
    origin.strip()
    for origin in settings.CORS_ORIGINS.split(",")
    if origin.strip()
]


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    logger.info("%s API starting", settings.APP_NAME)
    initialize_database()
    yield
    logger.info("%s API shutting down", settings.APP_NAME)


app = FastAPI(
    title=settings.APP_NAME,
    description=(
        "AI-powered food rescue and redistribution platform connecting "
        "restaurants, NGOs, volunteers and communities."
    ),
    version=settings.APP_VERSION,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=FRONTEND_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)
app.include_router(auth_router)
app.include_router(donations_router)
app.include_router(food_analyzer_router)
app.include_router(ngo_router)
app.include_router(ngo_alias_router)
app.include_router(volunteer_router)
app.include_router(public_router)
app.include_router(admin_router)


@app.exception_handler(HTTPException)
async def handle_http_exception(_: Request, exc: HTTPException) -> JSONResponse:
    """Return HTTP errors in FastAPI's standard JSON detail format."""
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail},
        headers=exc.headers,
    )


@app.get("/", tags=["General"])
async def root() -> dict[str, str]:
    """Return a short welcome message and API status."""
    return {
        "application": settings.APP_NAME,
        "message": "Welcome to FoodRescue AI",
        "status": "running",
        "version": settings.APP_VERSION,
    }


@app.get("/api/health", tags=["General"])
async def health_check() -> dict[str, str]:
    """Report that the API process is responsive."""
    return {
        "status": "healthy",
        "application": settings.APP_NAME,
        "version": settings.APP_VERSION,
    }
