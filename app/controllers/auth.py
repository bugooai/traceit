from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response

from app.core.credentials import SESSION_COOKIE, SESSION_LIFETIME_SECONDS
from app.core.database import MainDatabase
from app.schemas.auth import Account, LoginInput, NewMcpToken, TokenStatus
from app.services import auth
from app.utils.http import JsonRoute


router = APIRouter(prefix="/auth", tags=["登录"], route_class=JsonRoute)


def current_account(request: Request, database: MainDatabase) -> Account:
    return auth.signed_in_account(database, request.cookies.get(SESSION_COOKIE))


CurrentAccount = Annotated[Account, Depends(current_account)]


@router.post("/login", response_model=Account)
def login(payload: LoginInput, request: Request, response: Response, database: MainDatabase) -> Account:
    account, session = auth.sign_in(database, payload.username, payload.password.get_secret_value())
    auth.sign_out(database, request.cookies.get(SESSION_COOKIE))
    response.set_cookie(
        SESSION_COOKIE, session, max_age=SESSION_LIFETIME_SECONDS,
        httponly=True, samesite="strict", secure=request.url.scheme == "https",
    )
    return account


@router.get("/session", response_model=Account)
def get_session(account: CurrentAccount) -> Account:
    return account


@router.post("/logout")
def logout(request: Request, response: Response, database: MainDatabase):
    auth.sign_out(database, request.cookies.get(SESSION_COOKIE))
    response.delete_cookie(SESSION_COOKIE, httponly=True, samesite="strict", secure=request.url.scheme == "https")
    return {"ok": True}


@router.get("/mcp-token", response_model=TokenStatus)
def get_token_status(database: MainDatabase, account: CurrentAccount) -> TokenStatus:
    return TokenStatus(expires_at=auth.current_mcp_expiry(database, account.username))


@router.post("/mcp-token", status_code=201, response_model=NewMcpToken)
def create_token(database: MainDatabase, account: CurrentAccount) -> NewMcpToken:
    return auth.issue_mcp_token(database, account.username)


@router.delete("/mcp-token")
def revoke_token(database: MainDatabase, account: CurrentAccount):
    auth.revoke_mcp_token(database, account.username)
    return {"ok": True}
