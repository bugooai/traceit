from sqlalchemy import Column, DateTime, ForeignKey, Index, String, Table, Text

from app.models.work_item import metadata


accounts = Table(
    "auth_accounts", metadata,
    Column("username", String(16), primary_key=True),
    Column("password_hash", Text, nullable=False),
)

sessions = Table(
    "auth_sessions", metadata,
    Column("token_hash", String(64), primary_key=True),
    Column("username", ForeignKey("auth_accounts.username", ondelete="CASCADE"), nullable=False, index=True),
    Column("expires_at", DateTime(timezone=True), nullable=False),
)

mcp_tokens = Table(
    "auth_mcp_tokens", metadata,
    Column("username", ForeignKey("auth_accounts.username", ondelete="CASCADE"), primary_key=True),
    Column("token_hash", String(64), nullable=False),
    Column("expires_at", DateTime(timezone=True), nullable=False),
)
Index("auth_mcp_tokens_digest_uq", mcp_tokens.c.token_hash, unique=True)
