from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Path, Query, Response

from app.api.pagination import PageParams
from app.api.schemas import CreateReport, Notice, NoticeList, Report, ReportList
from app.auth.dependencies import CSRF_OPENAPI, CustomerReader, CustomerWriter, DbSession
from app.operations import notices, reports

router = APIRouter(tags=["Customer"])
Pagination = Annotated[PageParams, Query()]
NoticeId = Annotated[UUID, Path(alias="id")]


@router.get("/notifications", operation_id="listNotifications", response_model=NoticeList)
def list_notifications(
    principal: CustomerReader, page: Pagination, session: DbSession
) -> NoticeList:
    return notices.list_notifications(session, principal, page)


@router.post(
    "/notifications/{id}/read",
    operation_id="markNoticeRead",
    response_model=Notice,
    openapi_extra=CSRF_OPENAPI,
)
def mark_notice_read(principal: CustomerWriter, notice_id: NoticeId, session: DbSession) -> Notice:
    return notices.mark_notice_read(session, principal, notice_id)


@router.post(
    "/reports",
    operation_id="createReport",
    response_model=Report,
    status_code=201,
    responses={200: {"model": Report}},
    openapi_extra=CSRF_OPENAPI,
)
def create_report(
    principal: CustomerWriter, body: CreateReport, session: DbSession, response: Response
) -> Report:
    result, replayed = reports.create_report(session, principal, body)
    if replayed:
        response.status_code = 200
    return result


@router.get("/reports", operation_id="listOwnReports", response_model=ReportList)
def list_reports(principal: CustomerReader, page: Pagination, session: DbSession) -> ReportList:
    return reports.list_reports(session, principal, page)
