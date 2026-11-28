from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from starlette.concurrency import run_in_threadpool
from starlette.routing import Route

from app.configs.config import ROOT_DIR, Settings
from app.controllers import auth, defect, directory, workspace
from app.controllers.mcp import create_mcp_server
from app.core.database.engine import Database
from app.core.mcp_auth import RequireMcpToken
from app.utils.exception_handlers import register_exception_handlers


def register_app(settings: Settings | None = None) -> FastAPI:
    database = Database(settings or Settings())
    mcp_server = create_mcp_server(database)
    mcp_app = mcp_server.streamable_http_app(json_response=True, stateless_http=True, max_request_body_size=65536)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        try:
            await run_in_threadpool(database.initialize)
            async with mcp_server.session_manager.run():
                yield
        finally:
            await run_in_threadpool(database.dispose)

    app = FastAPI(title="Traceit", version="0.1.0", lifespan=lifespan)
    app.state.database = database
    register_exception_handlers(app)

    @app.middleware("http")
    async def set_response_headers(request: Request, call_next):
        origin = request.headers.get("origin")
        target_origin = f"{request.url.scheme}://{request.url.netloc}"
        if (request.url.path.startswith("/api/") and request.method in {"POST", "PATCH", "DELETE"}
                and origin is not None and origin != target_origin):
            response = JSONResponse({"error": "请从 Traceit 页面提交请求。"}, status_code=403)
        else:
            response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    app.include_router(auth.router, prefix="/api")
    for router in (workspace.router, directory.router, defect.router):
        app.include_router(router, prefix="/api", dependencies=[Depends(auth.current_account)])
    app.router.routes.append(Route("/mcp", endpoint=RequireMcpToken(mcp_app, database), include_in_schema=False))

    web = ROOT_DIR / "web"

    @app.api_route("/", methods=["GET", "HEAD"], include_in_schema=False)
    def index():
        return FileResponse(web / "index.html", media_type="text/html")

    @app.api_route("/styles.css", methods=["GET", "HEAD"], include_in_schema=False)
    def styles():
        return FileResponse(web / "styles.css", media_type="text/css")

    @app.api_route("/app.js", methods=["GET", "HEAD"], include_in_schema=False)
    def script():
        return FileResponse(web / "app.js", media_type="text/javascript")

    return app
