"""Customer evidence analysis service (`createAnalysis`, `getAnalysis`, `listAnalyses`).

Owns canonical input hashing, official-facts composition from owned records, short-transaction
admission/finalization (no DB transaction held across storage or model calls), S3 upload
compensation on DB failures, and safe public DTO projection without `_execution`.
"""

from __future__ import annotations

import hashlib
import json
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import and_, func, select, update
from sqlalchemy.orm import Session

from app import models
from app.api.pagination import PageParams
from app.api.schemas import (
    Analysis,
    AnalysisList,
    InvestigationDossier,
    ModelEvidence,
    OfficialFacts,
)
from app.auth.principal import Principal
from app.errors import ApplicationError
from app.evidence.ocr import OcrExtractor
from app.evidence.storage import EvidenceStorageError, EvidenceStore, make_evidence_key
from app.evidence.validation import ValidatedImage, validate_image_upload
from app.investigation.citations import build_partial_dossier, validate_customer_output
from app.investigation.language import OutputLanguage
from app.investigation.prompts import PROMPT_VERSION
from app.investigation.provider import ReasoningModel
from app.investigation.quotas import ANALYSIS_KINDS, admit_ai_run
from app.investigation.runner import InvestigationRunner
from app.investigation.schemas import InvestigationContext
from app.investigation.tools import ToolGateway
from app.settings import Settings
from app.transfers.locking import database_clock
from app.transfers.ownership import not_found

OUTPUT_VERSION = "guardian-ai-output-v1"


@dataclass(frozen=True, slots=True)
class AnalysisInput:
    client_request_id: UUID
    transfer_id: UUID | None = None
    order_id: UUID | None = None
    text: str | None = None
    image_bytes: bytes | None = None
    image_mime: str | None = None


def _utc(value: datetime | None) -> datetime | None:
    return None if value is None else value.astimezone(UTC)


def _canonical_digest(
    *,
    transfer_id: UUID | None,
    order_id: UUID | None,
    text: str | None,
    image: ValidatedImage | None,
) -> str:
    doc = {
        "transfer_id": None if transfer_id is None else str(transfer_id),
        "order_id": None if order_id is None else str(order_id),
        "text": text,
        "image_sha256": None if image is None else image.sha256,
        "image_mime": None if image is None else image.mime,
    }
    raw = json.dumps(doc, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _load_owned_official_facts(
    session: Session,
    principal: Principal,
    *,
    transfer_id: UUID | None,
    order_id: UUID | None,
) -> OfficialFacts:
    transfer_amount: int | None = None
    direction: Any = "UNKNOWN"
    if transfer_id is not None:
        transfer = session.scalar(
            select(models.Transfer)
            .join(
                models.Account,
                and_(
                    models.Account.sandbox_id == models.Transfer.sandbox_id,
                    models.Account.id == models.Transfer.sender_account_id,
                ),
            )
            .where(
                models.Transfer.sandbox_id == principal.sandbox_id,
                models.Transfer.id == transfer_id,
                models.Account.owner_actor_id == principal.actor_id,
            )
        )
        if transfer is None:
            raise not_found()
        transfer_amount = transfer.amount_vnd
        direction = "OUTGOING"

    refund_amount: int | None = None
    refund_status: Any = "UNKNOWN"
    return_fee: int | None = None
    fee_source: str | None = None
    order_reference: str | None = None
    order_amount: int | None = None
    if order_id is not None:
        order_pair = session.execute(
            select(models.Order, models.Refund)
            .outerjoin(
                models.Refund,
                and_(
                    models.Refund.sandbox_id == models.Order.sandbox_id,
                    models.Refund.order_id == models.Order.id,
                ),
            )
            .where(
                models.Order.sandbox_id == principal.sandbox_id,
                models.Order.id == order_id,
                models.Order.customer_actor_id == principal.actor_id,
            )
        ).one_or_none()
        if order_pair is None:
            raise not_found()
        order, refund = order_pair
        return_fee = order.return_fee_vnd
        fee_source = order.fee_source
        order_reference = order.order_reference
        order_amount = order.original_amount_vnd
        if refund is not None:
            refund_amount = refund.amount_vnd
            refund_status = refund.status

    return OfficialFacts(
        transfer_amount_vnd=transfer_amount,
        direction=direction,
        refund_amount_vnd=refund_amount,
        refund_status=refund_status,
        return_fee_vnd=return_fee,
        fee_source=fee_source,
        order_reference=order_reference,
        order_amount_vnd=order_amount,
    )


def analysis_view(row: models.AiRun, *, replayed: bool = False) -> Analysis:
    """Explicit allowlisted projection from `ai_runs` to public `Analysis` (never `_execution`)."""
    output = row.output or {}
    public = output.get("public_result") or {}
    raw_facts = public.get("official_facts")
    if raw_facts is not None:
        official_facts = OfficialFacts.model_validate(raw_facts)
    else:
        official_facts = OfficialFacts(
            transfer_amount_vnd=None,
            direction="UNKNOWN",
            refund_amount_vnd=None,
            refund_status="UNKNOWN",
            return_fee_vnd=None,
            fee_source=None,
        )
    raw_evidence = public.get("evidence")
    evidence = None if raw_evidence is None else ModelEvidence.model_validate(raw_evidence)
    raw_dossier = output.get("dossier")
    dossier = None if raw_dossier is None else InvestigationDossier.model_validate(raw_dossier)
    finding: Any = public.get("finding") or "UNCERTAIN"
    if row.status != "SUCCEEDED":
        finding = "UNCERTAIN"

    return Analysis(
        id=row.id,
        status=row.status,
        finding=finding,
        evidence=evidence,
        official_facts=official_facts,
        evidence_available=bool(row.evidence_object_key and row.evidence_mime),
        error_code=row.error_code,
        replayed=replayed,
        dossier=dossier,
        created_at=_utc(row.created_at),
    )


def _conditional_finalize(
    session: Session,
    *,
    sandbox_id: UUID,
    run_id: UUID,
    status: str,
    output: dict[str, Any],
    provider: str | None,
    model: str | None,
    error_code: str | None,
) -> models.AiRun:
    """Finalize a PENDING run conditionally so late results never overwrite TIMED_OUT."""
    now = database_clock(session)
    session.execute(
        update(models.AiRun)
        .where(
            models.AiRun.sandbox_id == sandbox_id,
            models.AiRun.id == run_id,
            models.AiRun.status == "PENDING",
        )
        .values(
            status=status,
            output=output,
            provider=provider,
            model=model,
            error_code=error_code,
            finished_at=now,
        )
    )
    session.commit()
    row = session.scalar(
        select(models.AiRun).where(
            models.AiRun.sandbox_id == sandbox_id,
            models.AiRun.id == run_id,
        )
    )
    if row is None:
        raise not_found()
    return row


def create_analysis(
    session_factory: Callable[[], Session],
    principal: Principal,
    data: AnalysisInput,
    *,
    settings: Settings,
    evidence_store: EvidenceStore,
    reasoning_model: ReasoningModel,
    ocr_extractor: OcrExtractor | None = None,
    output_language: OutputLanguage | None = None,
) -> Analysis:
    """Validate input, admit PENDING run, upload evidence, run bounded AI, and finalize."""
    if data.text is not None and len(data.text) > settings.ai_max_text_chars:
        raise ApplicationError(
            422, "VALIDATION_ERROR", "Submitted text exceeds the maximum length."
        )
    normalized_text = data.text if data.text is not None and data.text.strip() else None

    validated_image: ValidatedImage | None = None
    if data.image_bytes is not None:
        validated_image = validate_image_upload(
            data.image_bytes, data.image_mime, max_bytes=settings.ai_max_image_bytes
        )

    if normalized_text is None and validated_image is None:
        raise ApplicationError(422, "VALIDATION_ERROR", "Supply message text, an image, or both.")

    kind: Any = "IMAGE_ANALYSIS" if validated_image is not None else "TEXT_ANALYSIS"
    digest = _canonical_digest(
        transfer_id=data.transfer_id,
        order_id=data.order_id,
        text=normalized_text,
        image=validated_image,
    )

    # Short transaction 1: verify ownership, load official facts, and admit PENDING or replay.
    with session_factory() as db:
        official_facts = _load_owned_official_facts(
            db, principal, transfer_id=data.transfer_id, order_id=data.order_id
        )
        initial_output: dict[str, Any] = {
            "output_version": OUTPUT_VERSION,
            "public_result": {
                "finding": "UNCERTAIN",
                "evidence": None,
                "official_facts": official_facts.model_dump(mode="json"),
            },
            "dossier": None,
            "_execution": {"model_requests": 0, "tool_calls": 0},
        }
        admitted = admit_ai_run(
            db,
            principal=principal,
            client_request_id=data.client_request_id,
            kind=kind,
            input_digest=digest,
            input_text=normalized_text,
            transfer_id=data.transfer_id,
            order_id=data.order_id,
            prompt_version=PROMPT_VERSION,
            initial_output=initial_output,
            sandbox_hourly_limit=settings.ai_sandbox_hourly_limit,
            global_daily_limit=settings.ai_daily_global_limit,
        )
        if admitted.replayed:
            return analysis_view(admitted.run, replayed=True)
        run_id = admitted.run.id

    # Outside any DB transaction: upload validated image bytes if present.
    if validated_image is not None:
        object_key = make_evidence_key(principal.sandbox_id, run_id, validated_image.mime)
        # Durable cleanup anchor BEFORE uploading. MIME remains NULL until the upload is
        # confirmed, so a pending/crashed upload never claims evidence is available.
        with session_factory() as db:
            db.execute(
                update(models.AiRun)
                .where(
                    models.AiRun.sandbox_id == principal.sandbox_id,
                    models.AiRun.id == run_id,
                )
                .values(evidence_object_key=object_key, evidence_mime=None)
            )
            db.commit()
        try:
            evidence_store.put(object_key, validated_image.content, validated_image.mime)
        except EvidenceStorageError:
            with session_factory() as db:
                row = _conditional_finalize(
                    db,
                    sandbox_id=principal.sandbox_id,
                    run_id=run_id,
                    status="FAILED",
                    output={
                        "output_version": OUTPUT_VERSION,
                        "public_result": {
                            "finding": "UNCERTAIN",
                            "evidence": None,
                            "official_facts": official_facts.model_dump(mode="json"),
                        },
                        "dossier": None,
                        "_execution": {
                            "model_requests": 0,
                            "tool_calls": 0,
                            "error_code": "EVIDENCE_STORAGE_UNAVAILABLE",
                        },
                    },
                    provider=None,
                    model=None,
                    error_code="EVIDENCE_STORAGE_UNAVAILABLE",
                )
                return analysis_view(row, replayed=False)

        try:
            with session_factory() as db:
                db.execute(
                    update(models.AiRun)
                    .where(
                        models.AiRun.sandbox_id == principal.sandbox_id,
                        models.AiRun.id == run_id,
                    )
                    .values(
                        evidence_object_key=object_key,
                        evidence_mime=validated_image.mime,
                    )
                )
                db.commit()
        except Exception:
            try:
                evidence_store.delete(object_key)
            except EvidenceStorageError:
                pass
            raise

    # Outside any DB transaction: run optional bounded OCR (counted inside shared 20s deadline)
    # once for this newly admitted run, then execute the bounded read-only AI runner.
    deadline_monotonic = time.monotonic() + float(settings.ai_timeout_seconds)
    ocr_text: str | None = None
    ocr_status = "SKIPPED"
    ocr_seconds: float | None = None
    if validated_image is not None and ocr_extractor is not None:
        remaining_for_ocr = deadline_monotonic - time.monotonic()
        ocr_result = ocr_extractor.extract(
            validated_image.content, remaining_seconds=remaining_for_ocr
        )
        ocr_text = ocr_result.text
        ocr_status = ocr_result.status
        ocr_seconds = round(ocr_result.elapsed_seconds, 3)

    context = InvestigationContext(
        principal=principal,
        run_id=run_id,
        kind=kind,
        linked_transfer_id=data.transfer_id,
        linked_order_id=data.order_id,
        customer_text=normalized_text,
        image_bytes=None if validated_image is None else validated_image.content,
        image_mime=None if validated_image is None else validated_image.mime,
        deadline_monotonic=deadline_monotonic,
        ocr_text=ocr_text,
        ocr_status=ocr_status,
        output_language=output_language,
        max_model_requests=settings.ai_max_model_requests,
        max_tool_calls=settings.ai_max_tool_calls,
        max_output_tokens=settings.ai_max_output_tokens,
    )
    runner = InvestigationRunner(
        model=reasoning_model,
        tool_gateway=ToolGateway(session_factory),
        session_factory=session_factory,
        global_daily_limit=settings.ai_daily_global_limit,
    )
    result = runner.run_customer(context, official_facts=official_facts)

    if result.status == "SUCCEEDED" and result.parsed_output is not None:
        validated = (
            result.validated_result
            if result.validated_result is not None
            else validate_customer_output(result.parsed_output, official_facts, context)
        )
        exec_payload: dict[str, Any] = {
            "model_requests": result.model_requests,
            "tool_calls": result.tool_calls,
            "input_tokens": result.input_tokens,
            "output_tokens": result.output_tokens,
            "validated_supports": validated.validated_supports,
            "ocr_status": ocr_status,
        }
        if ocr_seconds is not None:
            exec_payload["ocr_seconds"] = ocr_seconds
        if result.global_quota_remaining is not None:
            exec_payload["global_quota_remaining"] = result.global_quota_remaining
        envelope: dict[str, Any] = {
            "output_version": OUTPUT_VERSION,
            "public_result": {
                "finding": validated.finding,
                "evidence": validated.evidence.model_dump(mode="json"),
                "official_facts": official_facts.model_dump(mode="json"),
            },
            "dossier": validated.dossier.model_dump(mode="json"),
            "_execution": exec_payload,
        }
        final_status = "SUCCEEDED"
        final_error = None
    else:
        limitation = (
            "Analysis timed out before completion; official facts remain valid."
            if result.status == "TIMED_OUT"
            else "Analysis could not complete; official facts remain valid."
        )
        partial = build_partial_dossier(context, limitation=limitation)
        exec_payload = {
            "model_requests": result.model_requests,
            "tool_calls": result.tool_calls,
            "input_tokens": result.input_tokens,
            "output_tokens": result.output_tokens,
            "error_code": result.error_code,
            "ocr_status": ocr_status,
        }
        if ocr_seconds is not None:
            exec_payload["ocr_seconds"] = ocr_seconds
        if result.global_quota_remaining is not None:
            exec_payload["global_quota_remaining"] = result.global_quota_remaining
        envelope = {
            "output_version": OUTPUT_VERSION,
            "public_result": {
                "finding": "UNCERTAIN",
                "evidence": None,
                "official_facts": official_facts.model_dump(mode="json"),
            },
            "dossier": partial.model_dump(mode="json"),
            "_execution": exec_payload,
        }
        final_status = result.status
        final_error = result.error_code

    with session_factory() as db:
        row = _conditional_finalize(
            db,
            sandbox_id=principal.sandbox_id,
            run_id=run_id,
            status=final_status,
            output=envelope,
            provider=result.provider,
            model=result.model,
            error_code=final_error,
        )
        return analysis_view(row, replayed=False)


def get_analysis(session: Session, principal: Principal, analysis_id: UUID) -> Analysis:
    """Return a customer analysis to its owning customer or a same-sandbox operator."""
    row = session.scalar(
        select(models.AiRun).where(
            models.AiRun.id == analysis_id,
            models.AiRun.sandbox_id == principal.sandbox_id,
            models.AiRun.kind.in_(ANALYSIS_KINDS),
        )
    )
    if row is None:
        raise not_found()
    if principal.role != "OPERATOR" and row.owner_actor_id != principal.actor_id:
        raise not_found()
    return analysis_view(row, replayed=False)


def list_analyses(session: Session, principal: Principal, page: PageParams) -> AnalysisList:
    """Customer's own analyses (IMAGE_ANALYSIS and TEXT_ANALYSIS), newest first."""
    scope = (
        models.AiRun.sandbox_id == principal.sandbox_id,
        models.AiRun.owner_actor_id == principal.actor_id,
        models.AiRun.kind.in_(ANALYSIS_KINDS),
    )
    total = session.execute(
        select(func.count()).select_from(models.AiRun).where(*scope)
    ).scalar_one()
    rows = session.scalars(
        select(models.AiRun)
        .where(*scope)
        .order_by(models.AiRun.created_at.desc(), models.AiRun.id.desc())
        .limit(page.limit)
        .offset(page.offset)
    ).all()
    return AnalysisList(
        items=[analysis_view(row, replayed=False) for row in rows],
        total=total,
        limit=page.limit,
        offset=page.offset,
    )


def latest_transfer_analysis(
    session: Session, sandbox_id: UUID, transfer_id: UUID
) -> Analysis | None:
    """Newest customer analysis linked to `transfer_id` within `sandbox_id`, if any."""
    row = session.scalar(
        select(models.AiRun)
        .where(
            models.AiRun.sandbox_id == sandbox_id,
            models.AiRun.transfer_id == transfer_id,
            models.AiRun.kind.in_(ANALYSIS_KINDS),
        )
        .order_by(models.AiRun.created_at.desc(), models.AiRun.id.desc())
        .limit(1)
    )
    return None if row is None else analysis_view(row, replayed=False)
