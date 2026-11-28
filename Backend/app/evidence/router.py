"""Authenticated private evidence streaming endpoint (`GET /api/v1/analyses/{id}/evidence`)."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Path, Request, Response
from sqlalchemy import select

from app import models
from app.auth.dependencies import DbSession, current_actor
from app.auth.principal import Principal
from app.errors import ApplicationError
from app.evidence.storage import EvidenceNotFoundError, EvidenceStorageError, EvidenceStore
from app.transfers.ownership import not_found

router = APIRouter(tags=["Customer"])
AnalysisId = Annotated[UUID, Path(alias="id")]
AnyActor = Annotated[Principal, Depends(current_actor)]
CUSTOMER_ANALYSIS_KINDS = ("IMAGE_ANALYSIS", "TEXT_ANALYSIS")


def evidence_store_of(request: Request) -> EvidenceStore:
    return request.app.state.evidence_store


@router.get(
    "/analyses/{id}/evidence",
    operation_id="getEvidence",
    response_class=Response,
    responses={
        200: {
            "description": "Validated source image",
            "content": {
                "image/png": {"schema": {"type": "string", "format": "binary"}},
                "image/jpeg": {"schema": {"type": "string", "format": "binary"}},
                "image/webp": {"schema": {"type": "string", "format": "binary"}},
            },
        }
    },
    description="Owning customer or same-sandbox operator. Stream private evidence with "
    "Cache-Control: no-store and Content-Type; return 404 if no image exists or outside scope.",
)
def get_evidence(
    analysis_id: AnalysisId,
    principal: AnyActor,
    request: Request,
    session: DbSession,
) -> Response:
    row = session.scalar(
        select(models.AiRun).where(
            models.AiRun.id == analysis_id,
            models.AiRun.sandbox_id == principal.sandbox_id,
            models.AiRun.kind.in_(CUSTOMER_ANALYSIS_KINDS),
        )
    )
    if row is None:
        raise not_found()
    if principal.role != "OPERATOR" and row.owner_actor_id != principal.actor_id:
        raise not_found()
    if row.evidence_object_key is None or row.evidence_mime is None:
        raise not_found()

    object_key, mime = row.evidence_object_key, row.evidence_mime
    session.close()  # Release DB connection before streaming from object storage.

    store = evidence_store_of(request)
    try:
        stored = store.get(object_key)
    except EvidenceNotFoundError:
        raise not_found() from None
    except EvidenceStorageError:
        raise ApplicationError(
            503, "SERVICE_UNAVAILABLE", "Private evidence storage is currently unavailable."
        ) from None

    return Response(
        content=stored.content,
        media_type=mime,
        headers={
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )
