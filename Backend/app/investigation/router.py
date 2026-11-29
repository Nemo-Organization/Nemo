"""Customer AI analysis HTTP routes (`createAnalysis`, `listAnalyses`, `getAnalysis`)."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Path, Query, Request, Response, UploadFile
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.api.pagination import PageParams
from app.api.schemas import Analysis, AnalysisList
from app.auth.dependencies import (
    CSRF_OPENAPI,
    ORIGIN_NOTE,
    CustomerReader,
    CustomerWriter,
    DbSession,
    current_actor,
    settings_of,
)
from app.auth.principal import Principal
from app.errors import ApplicationError
from app.investigation import service
from app.investigation.language import preferred_output_language

router = APIRouter(tags=["Customer"])
AnalysisId = Annotated[UUID, Path(alias="id")]
Pagination = Annotated[PageParams, Query()]
AnyActor = Annotated[Principal, Depends(current_actor)]
ALLOWED_ANALYSIS_FORM_FIELDS = frozenset(
    {"client_request_id", "transfer_id", "order_id", "text", "image"}
)


@router.post(
    "/analyses",
    operation_id="createAnalysis",
    status_code=201,
    response_model=Analysis,
    responses={200: {"model": Analysis, "description": "Exact idempotent replay"}},
    openapi_extra={
        **CSRF_OPENAPI,
        "requestBody": {
            "required": True,
            "content": {
                "multipart/form-data": {"schema": {"$ref": "#/components/schemas/CreateAnalysis"}}
            },
        },
    },
    description="CUSTOMER only. Bounded synchronous live evidence analysis (20s deadline, "
    "at most 3 model requests and 4 read-only tools). Accepts text and/or PNG/JPEG/WebP image "
    f"up to 5 MiB. Exact replay returns 200 without re-invoking the model. {ORIGIN_NOTE}",
)
async def create_analysis(
    principal: CustomerWriter,
    request: Request,
    response: Response,
    session: DbSession,
    client_request_id: Annotated[UUID, Form()],
    transfer_id: Annotated[UUID | None, Form()] = None,
    order_id: Annotated[UUID | None, Form()] = None,
    text: Annotated[str | None, Form()] = None,
    image: Annotated[UploadFile | None, File()] = None,
) -> Analysis:
    # Close the auth session immediately so no DB transaction/connection is held during upload/AI.
    session.close()
    settings = settings_of(request)
    engine = request.app.state.db_engine
    if engine is None:
        raise ApplicationError(503, "SERVICE_UNAVAILABLE", "Database is not configured.")

    form = await request.form()
    extra_keys = set(form.keys()) - ALLOWED_ANALYSIS_FORM_FIELDS
    if extra_keys or any(len(form.getlist(key)) > 1 for key in form.keys()):
        if image is not None:
            await image.close()
        raise ApplicationError(
            422, "VALIDATION_ERROR", "Unexpected or duplicate multipart form field."
        )

    image_bytes: bytes | None = None
    image_mime: str | None = None
    if image is not None:
        try:
            image_bytes = await image.read(settings.ai_max_image_bytes + 1)
            image_mime = image.content_type
        finally:
            await image.close()

    result = await run_in_threadpool(
        service.create_analysis,
        lambda: Session(engine),
        principal,
        service.AnalysisInput(
            client_request_id=client_request_id,
            transfer_id=transfer_id,
            order_id=order_id,
            text=text,
            image_bytes=image_bytes,
            image_mime=image_mime,
        ),
        settings=settings,
        evidence_store=request.app.state.evidence_store,
        reasoning_model=request.app.state.reasoning_model,
        ocr_extractor=getattr(request.app.state, "ocr_extractor", None),
        output_language=preferred_output_language(request.headers.get("Accept-Language")),
    )
    if result.replayed:
        response.status_code = 200
    return result


@router.get(
    "/analyses",
    operation_id="listAnalyses",
    response_model=AnalysisList,
    description="CUSTOMER only. Customer-owned evidence analyses (IMAGE_ANALYSIS and "
    "TEXT_ANALYSIS), newest first by created_at then ID.",
)
def list_analyses(principal: CustomerReader, page: Pagination, session: DbSession) -> AnalysisList:
    return service.list_analyses(session, principal, page)


@router.get(
    "/analyses/{id}",
    operation_id="getAnalysis",
    response_model=Analysis,
    description="Owning customer or same-sandbox operator. Returns the stored analysis without "
    "exposing private execution metadata.",
)
def get_analysis(analysis_id: AnalysisId, principal: AnyActor, session: DbSession) -> Analysis:
    return service.get_analysis(session, principal, analysis_id)
