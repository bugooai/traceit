from collections.abc import Callable
from datetime import datetime, timezone
from typing import Annotated

from pydantic import BaseModel, PlainSerializer

from app.common.error_code import ApiError


def text_field(label: str, limit: int, *, optional: bool = False) -> Callable:
    def clean(value: object) -> str | None:
        if not isinstance(value, str):
            raise ApiError(400, f"{label}必须为文本。")
        value = value.strip()
        if any("\ud800" <= character <= "\udfff" or character == "\0" for character in value):
            raise ApiError(400, f"{label}包含无效字符。")
        if not value and not optional:
            raise ApiError(400, f"请填写{label}。")
        if len(value) > limit:
            raise ApiError(400, f"{label}最多 {limit} 个字符。")
        return value or None

    return clean


def format_utc(value: datetime) -> str:
    utc = value.astimezone(timezone.utc).replace(tzinfo=None)
    return utc.isoformat(sep=" ", timespec="seconds")


UtcTimestamp = Annotated[datetime, PlainSerializer(format_utc, return_type=str, when_used="json")]


class ItemId(BaseModel):
    id: int
