from typing import Annotated

from fastapi import APIRouter, Query, Response

from app.api.pagination import PageParams
from app.api.schemas import CreateReport, Report, ReportList
from app.auth.dependencies import CSRF_OPENAPI, CustomerReader, CustomerWriter, DbSession
from app.operations import reports

router = APIRouter(tags=["Customer"])
Pagination = Annotated[PageParams, Query()]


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
