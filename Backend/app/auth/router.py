from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response

from app.api.schemas import AuthMode, JudgeLogin, Me
from app.auth import judge, service
from app.auth.dependencies import (
    CSRF_OPENAPI,
    ActorToken,
    DbSession,
    actor_mutation,
    clear_session_cookie,
    current_actor,
    require_origin,
    set_session_cookie,
    settings_of,
)
from app.auth.principal import Principal
from app.errors import ApplicationError

router = APIRouter()
ORIGIN_PARAMETER = {
    "name": "Origin",
    "in": "header",
    "required": True,
    "schema": {"type": "string"},
    "description": "Must exactly match the configured browser origin.",
}
JUDGE_LOGOUT_OPENAPI = {"parameters": [*CSRF_OPENAPI["parameters"], ORIGIN_PARAMETER]}


@router.get("/auth/mode", operation_id="getAuthMode", response_model=AuthMode, tags=["Auth"])
def get_auth_mode(request: Request) -> AuthMode:
    return AuthMode(mode=settings_of(request).auth_mode)


@router.post(
    "/auth/login",
    operation_id="judgeLogin",
    response_model=Me,
    dependencies=[Depends(require_origin)],
    tags=["Auth"],
    openapi_extra={"parameters": [ORIGIN_PARAMETER]},
)
def judge_login(body: JudgeLogin, request: Request, response: Response, session: DbSession) -> Me:
    settings = settings_of(request)
    if settings.auth_mode != "judge":
        raise ApplicationError(403, "AUTH_MODE_DENIED", "Judge sign-in is disabled.")
    result = judge.login(
        session,
        username=body.username,
        password=body.password,
        previous_actor_token=request.cookies.get(service.ACTOR_COOKIE),
        settings=settings,
        request_id=request.state.request_id,
    )
    set_session_cookie(response, service.ACTOR_COOKIE, result.issued, settings)
    clear_session_cookie(response, service.CONTROLLER_COOKIE, settings)
    return result.me


@router.post(
    "/auth/logout",
    operation_id="judgeLogout",
    status_code=204,
    response_class=Response,
    tags=["Auth"],
    openapi_extra=JUDGE_LOGOUT_OPENAPI,
)
def judge_logout(
    principal: Annotated[Principal, Depends(actor_mutation)],
    token: ActorToken,
    request: Request,
    response: Response,
    session: DbSession,
) -> Response:
    settings = settings_of(request)
    if settings.auth_mode != "judge":
        raise ApplicationError(403, "AUTH_MODE_DENIED", "Judge sign-out is disabled.")
    if token is None:
        raise service.session_expired()
    judge.logout(session, principal, token)
    clear_session_cookie(response, service.ACTOR_COOKIE, settings)
    clear_session_cookie(response, service.CONTROLLER_COOKIE, settings)
    response.status_code = 204
    return response


@router.get(
    "/me",
    operation_id="getMe",
    response_model=Me,
    tags=["Customer"],
    description="Current authenticated actor and owned accounts. Re-derives the actor CSRF "
    "token from the HttpOnly session cookie without changing session state. Transfers past "
    "their deadline are first expired so available funds never count a stale reservation.",
)
def get_me(
    principal: Annotated[Principal, Depends(current_actor)],
    token: ActorToken,
    session: DbSession,
) -> Me:
    if token is None:
        raise service.session_expired()
    return service.get_me(session, principal, token)
