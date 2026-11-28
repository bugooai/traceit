from starlette.concurrency import run_in_threadpool
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from app.core.database.engine import Database
from app.services.auth import verify_mcp_token


MCP_USERNAME = "traceit_mcp_username"


class RequireMcpToken:
    def __init__(self, app: ASGIApp, database: Database) -> None:
        self.app = app
        self.database = database

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        headers = Request(scope).headers.getlist("authorization")
        authorization = headers[0].split() if len(headers) == 1 else []
        username = None
        if len(authorization) == 2 and authorization[0].lower() == "bearer":
            username = await run_in_threadpool(verify_mcp_token, self.database, authorization[1])
        if username is not None:
            scope.setdefault("state", {})[MCP_USERNAME] = username
            await self.app(scope, receive, send)
            return
        response = JSONResponse(
            {"error": "需要有效的 Traceit MCP Token。"}, status_code=401,
            headers={"WWW-Authenticate": 'Bearer realm="Traceit MCP"'},
        )
        await response(scope, receive, send)
