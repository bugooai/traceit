import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from psycopg2 import errors
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException

from app.common.error_code import ApiError


logger = logging.getLogger("uvicorn.error")
UNIQUE_ERRORS = {
    "auth_accounts_pkey": "该账号已存在。",
    "users_username_uq": "该账号已存在。",
    "projects_code_uq": "项目代号已存在。",
    "users_email_uq": "邮箱已存在。",
}
DELETE_ERRORS = {
    "defects_project_fk": "该项目仍有关联缺陷。",
    "defects_assignee_fk": "该用户仍有指派的缺陷。",
}


def error_response(status: int, message: str, headers=None) -> JSONResponse:
    return JSONResponse({"error": message}, status_code=status, headers=headers)


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def handle_api_error(request: Request, error: ApiError) -> JSONResponse:
        return error_response(error.status, str(error))

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(request: Request, error: RequestValidationError) -> JSONResponse:
        if any(entry["loc"][0] == "path" for entry in error.errors()):
            return error_response(404, "找不到该接口。")
        return error_response(400, "提交的数据格式有误。")

    @app.exception_handler(HTTPException)
    async def handle_http_error(request: Request, error: HTTPException) -> JSONResponse:
        messages = {
            400: "提交的数据格式有误。",
            404: "找不到该接口。" if request.url.path.startswith("/api/") else "找不到该页面。",
            405: "该接口不支持此操作。",
        }
        return error_response(error.status_code, messages.get(error.status_code, str(error.detail)), error.headers)

    @app.exception_handler(SQLAlchemyError)
    async def handle_database_error(request: Request, error: SQLAlchemyError) -> JSONResponse:
        original = getattr(error, "orig", None)
        message = None
        if isinstance(original, errors.UniqueViolation):
            message = UNIQUE_ERRORS.get(original.diag.constraint_name)
        elif isinstance(original, errors.ForeignKeyViolation) and request.method == "DELETE":
            message = DELETE_ERRORS.get(original.diag.constraint_name)
        if message:
            return error_response(409, message)
        logger.error("Database operation failed (%s)", type(original or error).__name__)
        return error_response(500, "数据库操作失败，请稍后重试。")
