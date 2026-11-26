"""FastAPI application entrypoint with startup artifact loading and error handling."""

from __future__ import annotations

from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import API_DESCRIPTION, API_TITLE, API_VERSION
from app.ml.predictor import ChurnPredictorService
from app.routers import customers, dashboard, health, predictions
from app.services.analytics import DashboardAnalyticsService

logger = logging.getLogger("telecom_churn_api")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Load pre-trained pipeline and dataset analytics once at startup."""
    predictor = ChurnPredictorService()
    predictor.load()

    analytics = DashboardAnalyticsService()
    analytics.load()

    app.state.predictor = predictor
    app.state.analytics = analytics
    logger.info(
        "Loaded pre-trained XGBoost pipeline (threshold=%.2f) and %d customer records.",
        predictor.threshold,
        len(analytics.predictions_df) if analytics.predictions_df is not None else 0,
    )
    yield


app = FastAPI(
    title=API_TITLE,
    version=API_VERSION,
    description=API_DESCRIPTION,
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

ALLOWED_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "http://localhost:8000",
    "http://127.0.0.1:8000",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    """Return structured validation errors when request payloads fail schema checks."""
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "error": "Validation Error",
            "detail": exc.errors(),
        },
    )


@app.exception_handler(HTTPException)
async def http_exception_handler(
    request: Request, exc: HTTPException
) -> JSONResponse:
    """Return consistent JSON formatting for HTTP errors."""
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": "HTTP Error",
            "detail": exc.detail,
        },
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(
    request: Request, exc: Exception
) -> JSONResponse:
    """Catch unexpected server errors cleanly without leaking raw stack traces."""
    logger.exception("Unhandled server exception on %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "error": "Internal Server Error",
            "detail": "An unexpected error occurred while processing the request.",
        },
    )


app.include_router(health.router)
app.include_router(predictions.router)
app.include_router(dashboard.router)
app.include_router(customers.router)
