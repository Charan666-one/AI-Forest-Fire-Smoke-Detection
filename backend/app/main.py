"""FastAPI application: wiring, middleware, exception handling, and routes."""

import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from prometheus_fastapi_instrumentator import Instrumentator
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from .config import Settings, get_settings
from .logging_config import setup_logging
from .middleware import RequestContextMiddleware
from .ml import FireModel, ModelNotLoadedError
from .schemas import (
    FEATURE_NAMES,
    BatchFireData,
    BatchPredictionResponse,
    FireData,
    HealthResponse,
    ModelInfoResponse,
    PredictionResponse,
    RootResponse,
)
from .security import require_api_key

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Load the model once at startup and attach it to app state."""
    settings: Settings = app.state.settings
    setup_logging(settings.log_level, settings.json_logs)
    logger.info(
        "Starting %s v%s (env=%s)", settings.app_name, settings.version, settings.environment
    )
    app.state.model = FireModel(settings.model_path).load()
    yield
    logger.info("Shutting down")


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()

    # Docs are disabled in production to reduce surface area.
    docs_url = None if settings.is_production else "/docs"
    redoc_url = None if settings.is_production else "/redoc"

    app = FastAPI(
        title=settings.app_name,
        description="Predict forest fire and smoke risk from aerial-image spatial features.",
        version=settings.version,
        lifespan=lifespan,
        docs_url=docs_url,
        redoc_url=redoc_url,
    )
    app.state.settings = settings

    # --- rate limiting -----------------------------------------------------
    limiter = Limiter(key_func=get_remote_address, default_limits=[])
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_handler)

    # --- middleware (outermost first) --------------------------------------
    app.add_middleware(RequestContextMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.origins,
        allow_credentials=True,
        allow_methods=["GET", "POST"],
        allow_headers=["*"],
        expose_headers=["X-Request-ID", "X-Process-Time-Ms"],
    )

    # --- metrics -----------------------------------------------------------
    Instrumentator(excluded_handlers=["/metrics", "/health"]).instrument(app).expose(
        app, endpoint="/metrics", include_in_schema=False
    )

    # --- exception handlers ------------------------------------------------
    @app.exception_handler(ModelNotLoadedError)
    async def _model_not_loaded(request: Request, exc: ModelNotLoadedError):
        logger.error("Inference requested but model not loaded: %s", exc)
        return JSONResponse(status_code=503, content={"detail": "Model is not available"})

    @app.exception_handler(Exception)
    async def _unhandled(request: Request, exc: Exception):
        request_id = getattr(request.state, "request_id", None)
        logger.exception("Unhandled error [request_id=%s]", request_id)
        # Never leak internals to clients; detail only outside production.
        detail = "Internal server error"
        if not settings.is_production:
            detail = f"{type(exc).__name__}: {exc}"
        return JSONResponse(
            status_code=500,
            content={"detail": detail, "request_id": request_id},
        )

    def get_model(request: Request) -> FireModel:
        return request.app.state.model

    # ---------------------------------------------------------------- routes

    @app.get("/", response_model=RootResponse, tags=["meta"])
    def home():
        return RootResponse(
            project="AI-Based Forest Fire & Smoke Detection",
            status="API Running",
            model="Random Forest Classifier",
            features=len(FEATURE_NAMES),
            version=settings.version,
            docs=docs_url or "disabled",
        )

    @app.get("/health", response_model=HealthResponse, tags=["meta"])
    def health_check(model: FireModel = Depends(get_model)):
        return HealthResponse(
            status="healthy" if model.is_loaded else "degraded",
            model_loaded=model.is_loaded,
        )

    @app.post(
        "/predict",
        response_model=PredictionResponse,
        tags=["inference"],
        dependencies=[Depends(require_api_key)],
    )
    @limiter.limit(settings.rate_limit)
    def predict(request: Request, data: FireData, model: FireModel = Depends(get_model)):
        result = model.predict(data.model_dump())
        return PredictionResponse(
            **result,
            model_version=settings.version,
            message=(
                "Potential fire/smoke region detected"
                if result["fire_detected"]
                else "No fire risk detected"
            ),
        )

    @app.post(
        "/predict-batch",
        response_model=BatchPredictionResponse,
        tags=["inference"],
        dependencies=[Depends(require_api_key)],
    )
    @limiter.limit(settings.rate_limit)
    def predict_batch(request: Request, batch: BatchFireData, model: FireModel = Depends(get_model)):
        results = model.predict_batch([s.model_dump() for s in batch.samples])
        return BatchPredictionResponse(total_samples=len(results), results=results)

    @app.get("/model-info", response_model=ModelInfoResponse, tags=["meta"])
    def model_info(model: FireModel = Depends(get_model)):
        return ModelInfoResponse(
            algorithm="Random Forest Classifier",
            use_case="Drone-based wildfire & smoke detection",
            input_features=FEATURE_NAMES,
            feature_importance=model.feature_importance(),
            output="Binary Fire Classification",
            version=settings.version,
        )

    return app


async def _rate_limit_handler(request: Request, exc: RateLimitExceeded):
    request_id = getattr(request.state, "request_id", None)
    return JSONResponse(
        status_code=429,
        content={"detail": "Rate limit exceeded. Try again later.", "request_id": request_id},
    )


app = create_app()
