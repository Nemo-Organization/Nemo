from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Path, Query, Request
from pydantic.json_schema import SkipJsonSchema
from sqlalchemy.orm import Session

from app.api.pagination import PageParams
from app.api.schemas import (
    AuditEventList,
    CreateRestriction,
    InvestigateReport,
    Investigation,
    NoticePreview,
    OpsHoldDetail,
    PublishNotice,
    PublishResult,
    Refund,
    Report,
    ReportDetail,
    ReportList,
    Restriction,
    RestrictionList,
    ReviewHold,
    ReviewReport,
    RevokeRestriction,
    Trace,
    Transfer,
    TransferList,
)
from app.auth.dependencies import (
    CSRF_OPENAPI,
    ORIGIN_NOTE,
    DbSession,
    OperatorReader,
    OperatorWriter,
    settings_of,
)
from app.demo import refunds
from app.errors import ApplicationError
from app.investigation.grouping import investigate_report
from app.investigation.language import preferred_output_language
from app.operations import audit, holds, notices, reports, restrictions

router = APIRouter(tags=["Operations"])
Pagination = Annotated[PageParams, Query()]
TransferId = Annotated[UUID, Path(alias="id")]
ReportId = Annotated[UUID, Path(alias="id")]
RestrictionId = Annotated[UUID, Path(alias="id")]
RefundId = Annotated[UUID, Path(alias="id")]


@router.post(
    "/ops/refunds/{id}/settle",
    operation_id="settleJudgeRefund",
    response_model=Refund,
    openapi_extra=CSRF_OPENAPI,
    description="Judge mode only. OPERATOR settles an approved refund in the same sandbox once. "
    "Repeat returns the stored result without a second credit.",
)
def settle_judge_refund(
    principal: OperatorWriter, refund_id: RefundId, request: Request, session: DbSession
) -> Refund:
    if settings_of(request).auth_mode != "judge":
        raise ApplicationError(403, "AUTH_MODE_DENIED", "Judge refund settlement is disabled.")
    return refunds.settle_refund(session, principal, refund_id)


@router.get(
    "/ops/reports/{id}/notice-preview", operation_id="previewNotice", response_model=NoticePreview
)
def preview_notice(
    principal: OperatorReader, report_id: ReportId, batch_id: UUID, session: DbSession
) -> NoticePreview:
    return notices.preview_notices(session, principal, report_id, batch_id)


@router.post(
    "/ops/reports/{id}/notices",
    operation_id="publishNotices",
    response_model=PublishResult,
    openapi_extra=CSRF_OPENAPI,
)
def publish_notices(
    principal: OperatorWriter, report_id: ReportId, body: PublishNotice, session: DbSession
) -> PublishResult:
    return notices.publish_notices(session, principal, report_id, body)


@router.get("/ops/audit-events", operation_id="listAudit", response_model=AuditEventList)
def list_audit(principal: OperatorReader, page: Pagination, session: DbSession) -> AuditEventList:
    return audit.list_audit(session, principal, page)


@router.get("/ops/reports/{id}/trace", operation_id="traceReport", response_model=Trace)
def trace_report(principal: OperatorReader, report_id: ReportId, session: DbSession) -> Trace:
    return reports.trace_report(session, principal, report_id)


@router.post(
    "/ops/reports/{id}/investigate",
    operation_id="investigateReport",
    response_model=Investigation,
    openapi_extra=CSRF_OPENAPI,
)
def investigate(
    principal: OperatorWriter,
    report_id: ReportId,
    body: InvestigateReport,
    request: Request,
    session: DbSession,
) -> Investigation:
    session.close()
    engine = request.app.state.db_engine
    reasoning_model = (
        getattr(request.app.state, "ops_reasoning_model", None) or request.app.state.reasoning_model
    )
    return investigate_report(
        lambda: Session(engine),
        principal,
        report_id,
        body.client_request_id,
        settings=settings_of(request),
        reasoning_model=reasoning_model,
        output_language=preferred_output_language(request.headers.get("Accept-Language")),
    )


@router.get(
    "/ops/recipient-restrictions", operation_id="listRestrictions", response_model=RestrictionList
)
def list_restrictions(
    principal: OperatorReader,
    page: Pagination,
    session: DbSession,
    recipient_account_id: UUID | SkipJsonSchema[None] = None,
) -> RestrictionList:
    return restrictions.list_restrictions(session, principal, page, recipient_account_id)


@router.post(
    "/ops/recipient-restrictions",
    operation_id="createRestriction",
    status_code=201,
    response_model=Restriction,
    openapi_extra=CSRF_OPENAPI,
)
def create_restriction(
    principal: OperatorWriter, body: CreateRestriction, session: DbSession
) -> Restriction:
    return restrictions.create_restriction(session, principal, body)


@router.post(
    "/ops/recipient-restrictions/{id}/revoke",
    operation_id="revokeRestriction",
    response_model=Restriction,
    openapi_extra=CSRF_OPENAPI,
)
def revoke_restriction(
    principal: OperatorWriter,
    restriction_id: RestrictionId,
    body: RevokeRestriction,
    session: DbSession,
) -> Restriction:
    return restrictions.revoke_restriction(session, principal, restriction_id, body.reason)


@router.get("/ops/reports", operation_id="listOpsReports", response_model=ReportList)
def list_reports(principal: OperatorReader, page: Pagination, session: DbSession) -> ReportList:
    return reports.list_reports(session, principal, page)


@router.get("/ops/reports/{id}", operation_id="getOpsReport", response_model=ReportDetail)
def get_report(principal: OperatorReader, report_id: ReportId, session: DbSession) -> ReportDetail:
    return reports.get_report_detail(session, principal, report_id)


@router.patch(
    "/ops/reports/{id}",
    operation_id="reviewReport",
    response_model=Report,
    openapi_extra=CSRF_OPENAPI,
)
def review_report(
    principal: OperatorWriter, report_id: ReportId, body: ReviewReport, session: DbSession
) -> Report:
    return reports.review_report(session, principal, report_id, body)


@router.get(
    "/ops/holds",
    operation_id="listHolds",
    response_model=TransferList,
    description="OPERATOR only. Current RISK_HELD and READY transfers of this sandbox, after "
    "expiry reconciliation: passed deadlines are expired and their reservations released "
    "first. Newest created_at first, then ID descending; total counts before paging.",
)
def list_holds(principal: OperatorReader, page: Pagination, session: DbSession) -> TransferList:
    return holds.list_holds(session, principal, page)


@router.get(
    "/ops/holds/{id}",
    operation_id="getOpsHold",
    response_model=OpsHoldDetail,
    description="OPERATOR only. Same-sandbox transfer detail for hold review, after expiry "
    "reconciliation, including sender actor, linked analysis if any, and recipient restriction "
    "history. Another sandbox's or an unknown transfer is 404.",
)
def get_hold(
    principal: OperatorReader, transfer_id: TransferId, session: DbSession
) -> OpsHoldDetail:
    return holds.get_hold(session, principal, transfer_id)


@router.post(
    "/ops/transfers/{id}/review",
    operation_id="reviewHold",
    response_model=Transfer,
    openapi_extra=CSRF_OPENAPI,
    description="OPERATOR only. APPROVE turns RISK_HELD into READY and binds clearance to the "
    "recipient's current HOLD restriction (or, if none is active, the one that placed the "
    "hold). It keeps the reservation and original deadline and does not send money; the "
    "customer must confirm again. REJECT releases the reservation once and returns REJECTED. "
    "Repeating the same decision returns the stored result; any other state or decision, "
    "including a passed deadline, is 409 STATE_CONFLICT with current_transfer. Another "
    f"sandbox's or an unknown transfer is 404. {ORIGIN_NOTE}",
)
def review_hold(
    principal: OperatorWriter, transfer_id: TransferId, body: ReviewHold, session: DbSession
) -> Transfer:
    return holds.review_hold(session, principal, transfer_id, body)
