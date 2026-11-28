from datetime import datetime

from sqlalchemy import delete, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.engine import Connection

from app.models.auth import accounts, mcp_tokens, sessions


def create_account(connection: Connection, username: str, password_hash: str) -> None:
    connection.execute(accounts.insert().values(username=username, password_hash=password_hash))


def save_password(connection: Connection, username: str, password_hash: str) -> bool:
    updated = connection.execute(
        accounts.update().where(accounts.c.username == username).values(password_hash=password_hash)
    )
    if not updated.rowcount:
        return False
    connection.execute(delete(sessions).where(sessions.c.username == username))
    connection.execute(delete(mcp_tokens).where(mcp_tokens.c.username == username))
    return True


def delete_account(connection: Connection, username: str) -> None:
    connection.execute(
        delete(accounts).where(accounts.c.username == username)
    )


def account_for_login(connection: Connection, username: str) -> str | None:
    statement = select(accounts.c.password_hash).where(accounts.c.username == username).with_for_update(read=True)
    return connection.scalar(statement)


def create_session(connection: Connection, username: str, digest: str, expires_at: datetime) -> None:
    connection.execute(
        delete(sessions).where(sessions.c.username == username, sessions.c.expires_at <= func.now())
    )
    connection.execute(sessions.insert().values(username=username, token_hash=digest, expires_at=expires_at))


def session_username(connection: Connection, digest: str) -> str | None:
    return connection.scalar(
        select(sessions.c.username).where(sessions.c.token_hash == digest, sessions.c.expires_at > func.now())
    )


def delete_session(connection: Connection, digest: str) -> None:
    connection.execute(delete(sessions).where(sessions.c.token_hash == digest))


def rotate_mcp_token(connection: Connection, username: str, digest: str, expires_at: datetime) -> None:
    values = {"token_hash": digest, "expires_at": expires_at}
    connection.execute(
        insert(mcp_tokens).values(username=username, **values)
        .on_conflict_do_update(index_elements=[mcp_tokens.c.username], set_=values)
    )


def mcp_token_expiry(connection: Connection, username: str) -> datetime | None:
    return connection.scalar(
        select(mcp_tokens.c.expires_at).where(mcp_tokens.c.username == username, mcp_tokens.c.expires_at > func.now())
    )


def mcp_token_username(connection: Connection, digest: str) -> str | None:
    return connection.scalar(
        select(mcp_tokens.c.username).where(mcp_tokens.c.token_hash == digest, mcp_tokens.c.expires_at > func.now())
    )


def delete_mcp_token(connection: Connection, username: str) -> None:
    connection.execute(delete(mcp_tokens).where(mcp_tokens.c.username == username))
