import secrets
from datetime import UTC, datetime, timedelta

from app.common.error_code import ApiError
from app.core.credentials import (
    MCP_TOKEN_LIFETIME_DAYS, SESSION_LIFETIME_SECONDS, hash_password, normalize_username, token_hash,
    valid_mcp_token, valid_session, verify_password,
)
from app.core.database.engine import Database
from app.dao import auth as dao
from app.schemas.auth import Account, NewMcpToken


def set_password(database: Database, username: str, password: str) -> None:
    username = normalize_username(username)
    if username is None:
        raise ValueError("账号格式不正确。")
    if password != username and not 12 <= len(password) <= 128:
        raise ValueError("密码需要 12 至 128 个字符。")
    digest = hash_password(password)
    with database.transaction() as connection:
        if not dao.save_password(connection, username, digest):
            raise ValueError("该账号不存在。")


def sign_in(database: Database, username: str, password: str) -> tuple[Account, str]:
    with database.transaction() as connection:
        stored = dao.account_for_login(connection, username)
        if not verify_password(password, stored):
            raise ApiError(401, "账号或密码不正确。")
        token = secrets.token_urlsafe(32)
        expires_at = datetime.now(UTC) + timedelta(seconds=SESSION_LIFETIME_SECONDS)
        dao.create_session(connection, username, token_hash(token), expires_at)
        return Account(username=username), token


def signed_in_account(database: Database, session: str | None) -> Account:
    if valid_session(session):
        with database.transaction(read_only=True) as connection:
            username = dao.session_username(connection, token_hash(session))
            if username:
                return Account(username=username)
    raise ApiError(401, "请先登录。")


def sign_out(database: Database, session: str | None) -> None:
    if valid_session(session):
        with database.transaction() as connection:
            dao.delete_session(connection, token_hash(session))


def current_mcp_expiry(database: Database, username: str) -> datetime | None:
    with database.transaction(read_only=True) as connection:
        return dao.mcp_token_expiry(connection, username)


def issue_mcp_token(database: Database, username: str) -> NewMcpToken:
    token = "trc_" + secrets.token_urlsafe(32)
    expires_at = datetime.now(UTC) + timedelta(days=MCP_TOKEN_LIFETIME_DAYS)
    with database.transaction() as connection:
        dao.rotate_mcp_token(connection, username, token_hash(token), expires_at)
    return NewMcpToken(token=token, expires_at=expires_at)


def revoke_mcp_token(database: Database, username: str) -> None:
    with database.transaction() as connection:
        dao.delete_mcp_token(connection, username)


def verify_mcp_token(database: Database, token: str | None) -> str | None:
    if not valid_mcp_token(token):
        return None
    with database.transaction(read_only=True) as connection:
        return dao.mcp_token_username(connection, token_hash(token))
