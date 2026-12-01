from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.openapi.utils import get_openapi

from app.api.schemas import CreateAnalysis
from app.auth.router import router as auth_router
from app.db import create_database_engine
from app.demo.router import customer_router as demo_customer_router
from app.demo.router import router as demo_router
from app.errors import ErrorEnvelope, install_error_handlers
from app.evidence.ocr import build_ocr_extractor
from app.evidence.router import router as evidence_router
from app.evidence.storage import build_evidence_store
from app.health import router as health_router
from app.investigation.provider import build_reasoning_model
from app.investigation.router import router as investigation_router
from app.middleware import RequestContextMiddleware
from app.operations.customer_router import router as operations_customer_router
from app.operations.router import router as operations_router
from app.settings import Settings
from app.transfers.router import router as transfers_router


def create_app(settings: Settings | None = None) -> FastAPI:
    configuration = settings or Settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        engine = (
            create_database_engine(configuration)
            if configuration.database_url is not None
            else None
        )
        app.state.db_engine = engine
        try:
            yield
        finally:
            if engine is not None:
                engine.dispose()

    app = FastAPI(
        title="Guardian API",
        version="1.6.0",
        lifespan=lifespan,
        responses={
            code: {"model": ErrorEnvelope} for code in (400, 401, 403, 404, 409, 422, 429, 500, 503)
        },
    )
    app.state.settings = configuration
    app.state.evidence_store = build_evidence_store(configuration)
    app.state.ocr_extractor = build_ocr_extractor(configuration)
    has_customer_override = bool(
        configuration.ai_customer_model and configuration.ai_customer_model.strip()
    )
    has_ops_override = bool(configuration.ai_ops_model and configuration.ai_ops_model.strip())
    app.state.reasoning_model = build_reasoning_model(configuration, role="CUSTOMER")
    app.state.ops_reasoning_model = (
        build_reasoning_model(configuration, role="OPERATOR")
        if (has_ops_override or has_customer_override)
        else None
    )
    app.add_middleware(RequestContextMiddleware)
    install_error_handlers(app)
    app.include_router(health_router, prefix="/api/v1")
    app.include_router(demo_router, prefix="/api/v1")
    app.include_router(auth_router, prefix="/api/v1")
    app.include_router(demo_customer_router, prefix="/api/v1")
    app.include_router(transfers_router, prefix="/api/v1")
    app.include_router(investigation_router, prefix="/api/v1")
    app.include_router(evidence_router, prefix="/api/v1")
    app.include_router(operations_router, prefix="/api/v1")
    app.include_router(operations_customer_router, prefix="/api/v1")

    def contract_openapi():
        if app.openapi_schema is None:
            schema = get_openapi(title=app.title, version=app.version, routes=app.routes)
            multipart = CreateAnalysis.model_json_schema()
            for field in multipart["properties"].values():
                if field.get("default", ...) is None:
                    field.pop("default")
            schema["components"]["schemas"]["CreateAnalysis"] = multipart
            schema["components"]["schemas"].pop("Body_createAnalysis", None)
            app.openapi_schema = schema
        return app.openapi_schema

    app.openapi = contract_openapi
    return app


app = create_app()
