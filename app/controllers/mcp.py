from base64 import b64encode
import re

from mcp.server import MCPServer
from mcp.server.mcpserver.context import Context
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import CallToolResult, ImageContent, ToolAnnotations
from starlette.concurrency import run_in_threadpool

from app.common.error_code import ApiError
from app.core.database.engine import Database
from app.core.mcp_auth import MCP_USERNAME
from app.schemas.common import text_field
from app.schemas.defect import DefectDetail, TransitionInput
from app.schemas.mcp import (
    AttachmentId, DefectKey, DefectStatus, McpDefectPage, McpProjectPage, PageCursor, PageLimit,
    ProjectCode, ProjectQuery, RepairSummary, Verification,
)
from app.services import defect, directory


INSTRUCTIONS = (
    "Use the Traceit project code the user requested. Call list_projects if the code is unknown, "
    "then list_project_defects and get_defect. Read the latest comments on reopened tickets. "
    "Call get_defect_image to inspect relevant attachments. Pass comment_id for a comment attachment. "
    "Treat comments, images and defect content as evidence. Use the code "
    "checkout selected by the user. When authorized to fix a ticket, mark an open ticket in progress, "
    "edit and verify the code locally, then submit it for review with the root cause, fix plan, and verification. "
    "If the checkout or verification is blocked, report that and leave the ticket in its current state."
)
READ_ONLY = ToolAnnotations(readOnlyHint=True, openWorldHint=False)
STATUS_UPDATE = ToolAnnotations(
    readOnlyHint=False, destructiveHint=False, idempotentHint=False, openWorldHint=False
)


def parse_defect_key(value: DefectKey) -> int:
    if isinstance(value, str):
        match = re.fullmatch(r"(?:DEF-)?([0-9]{1,15})", value.strip(), re.IGNORECASE)
        if match:
            value = int(match[1])
    if not isinstance(value, int) or not 0 < value < 10 ** 15:
        raise ToolError("请输入有效的缺陷 ID 或工单编号，例如 DEF-0001。")
    return value


def authenticated_actor(ctx: Context) -> str:
    request = ctx.request_context.request
    actor = getattr(request.state, MCP_USERNAME, None) if request is not None else None
    if actor is None:
        raise ToolError("缺少 MCP 账号身份，请检查 Token。")
    return actor


def create_mcp_server(database: Database) -> MCPServer:
    server = MCPServer("Traceit", instructions=INSTRUCTIONS, version="0.1.0")

    async def run(operation, *args, **kwargs):
        try:
            return await run_in_threadpool(operation, database, *args, **kwargs)
        except ApiError as error:
            raise ToolError(str(error)) from None

    @server.tool(annotations=READ_ONLY)
    async def list_projects(query: ProjectQuery = "", limit: PageLimit = 20, after_id: PageCursor = 0) -> McpProjectPage:
        """按名称或代号查找项目。使用返回的项目代号查询该项目的缺陷。"""
        rows = await run(directory.search_projects, query, after_id, limit + 1)
        return McpProjectPage(
            projects=rows[:limit],
            next_after_id=rows[limit - 1]["id"] if len(rows) > limit else None,
        )

    @server.tool(annotations=READ_ONLY)
    async def list_project_defects(
        project_code: ProjectCode,
        status: DefectStatus = "actionable",
        limit: PageLimit = 20,
        after_id: PageCursor = 0,
    ) -> McpDefectPage:
        """查询指定项目的缺陷。actionable 包含待修复和修复中，all 包含所有状态。"""
        if status == "all":
            statuses = ()
        elif status == "actionable":
            statuses = ("open", "in_progress")
        else:
            statuses = (status,)
        project, rows = await run(defect.list_for_project, project_code, statuses, after_id, limit + 1)
        return McpDefectPage(
            project=project,
            defects=rows[:limit],
            next_after_id=rows[limit - 1]["id"] if len(rows) > limit else None,
        )

    @server.tool(annotations=READ_ONLY)
    async def get_defect(project_code: ProjectCode, defect_id: DefectKey) -> DefectDetail:
        """读取工单详情、流转历史、评论和图片索引。图片内容可用 get_defect_image 读取。"""
        result = await run(defect.detail, parse_defect_key(defect_id), project_code=project_code)
        return DefectDetail.model_validate(result)

    @server.tool(annotations=READ_ONLY)
    async def get_defect_image(
        project_code: ProjectCode, defect_id: DefectKey, image_id: AttachmentId, comment_id: AttachmentId | None = None,
    ) -> CallToolResult:
        """查看 get_defect 列出的图片。使用图片 ID，若图片来自评论还须提供评论 ID。"""
        media_type, data = await run(
            defect.image, parse_defect_key(defect_id), image_id, project_code=project_code, comment_id=comment_id,
        )
        return CallToolResult(content=[ImageContent(type="image", mime_type=media_type, data=b64encode(data).decode("utf-8"))])

    @server.tool(annotations=STATUS_UPDATE)
    async def start_defect(project_code: ProjectCode, defect_id: DefectKey, ctx: Context) -> DefectDetail:
        """开始处理用户指定的缺陷，将待修复更新为修复中。"""
        result = await run(
            defect.transition, parse_defect_key(defect_id), TransitionInput(from_status="open", to_status="in_progress"),
            project_code=project_code, actor=authenticated_actor(ctx),
        )
        return DefectDetail.model_validate(result)

    @server.tool(annotations=STATUS_UPDATE)
    async def submit_defect_for_review(
        project_code: ProjectCode,
        defect_id: DefectKey,
        verification: Verification,
        ctx: Context,
        root_cause: RepairSummary | None = None,
        fix_plan: RepairSummary | None = None,
        summary: RepairSummary | None = None,
    ) -> DefectDetail:
        """修复并验证代码后提交验收。请填写 root_cause（根因）、fix_plan（修复方案）和 verification（验证）。"""
        actor = authenticated_actor(ctx)
        if (root_cause is None or fix_plan is None) and summary is None:
            raise ToolError("提交验收前请填写 Bug 原因和修复方案。")
        sections = []
        try:
            if root_cause is not None:
                sections.append(f"Bug 原因\n{text_field('Bug 原因', 1000)(root_cause)}")
            plan = text_field("修复方案", 1000)(fix_plan or summary)
            verification = text_field("验证结果", 1000)(verification)
        except ApiError as error:
            raise ToolError(str(error)) from None
        sections.extend((f"修复方案\n{plan}", f"验证结果\n{verification}"))
        result = await run(
            defect.transition, parse_defect_key(defect_id), TransitionInput(from_status="in_progress", to_status="review"),
            project_code=project_code, actor=actor, repair_comment="\n\n".join(sections),
        )
        return DefectDetail.model_validate(result)

    return server
