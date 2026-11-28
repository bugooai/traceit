import re
from typing import Annotated

from pydantic import BaseModel, BeforeValidator, field_validator

from app.common.error_code import ApiError
from app.core.credentials import normalize_username
from app.schemas.common import ItemId, text_field


class ProjectInput(BaseModel):
    name: Annotated[str, BeforeValidator(text_field("项目名称", 60))]
    code: Annotated[str, BeforeValidator(text_field("项目代号", 12))]

    @field_validator("code")
    @classmethod
    def validate_code(cls, value: str) -> str:
        code = value.upper()
        if not re.fullmatch(r"[A-Z][A-Z0-9]{0,11}", code):
            raise ApiError(400, "项目代号以英文字母开头，仅使用英文字母和数字。")
        return code


class UserInput(BaseModel):
    name: Annotated[str, BeforeValidator(text_field("姓名", 40))]
    email: Annotated[str | None, BeforeValidator(text_field("邮箱", 254, optional=True))] = None
    username: str | None = None

    @field_validator("username")
    @classmethod
    def validate_username(cls, value: str | None) -> str | None:
        if value is None:
            return None
        username = normalize_username(value)
        if username is None:
            raise ApiError(400, "账号使用 1 至 16 位字母、数字、点、下划线或连字符，并以字母或数字开头。")
        return username

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str | None) -> str | None:
        if value and not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value):
            raise ApiError(400, "请输入有效的邮箱地址。")
        return value


class ProjectSummary(ItemId):
    name: str
    code: str
    defect_count: int


class UserSummary(ItemId):
    name: str
    username: str
    email: str | None
    defect_count: int
