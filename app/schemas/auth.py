from typing import Annotated

from pydantic import BaseModel, Field, SecretStr, StringConstraints

from app.schemas.common import UtcTimestamp


class LoginInput(BaseModel):
    username: Annotated[str, StringConstraints(strip_whitespace=True, to_lower=True, min_length=1, max_length=40)]
    password: Annotated[SecretStr, Field(min_length=1, max_length=128)]


class Account(BaseModel):
    username: str


class TokenStatus(BaseModel):
    expires_at: UtcTimestamp | None


class NewMcpToken(TokenStatus):
    token: str
