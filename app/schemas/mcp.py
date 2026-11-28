from typing import Annotated, Literal

from pydantic import BaseModel, Field, StrictInt, StringConstraints, computed_field

from app.schemas.common import ItemId, UtcTimestamp


ProjectCode = Annotated[
    str,
    StringConstraints(strip_whitespace=True, pattern=r"^[A-Za-z][A-Za-z0-9]{0,11}$"),
    Field(description="Traceit 项目代号，不区分大小写。"),
]
ProjectQuery = Annotated[str, Field(max_length=60, description="项目名称或代号的一部分。")]
DefectKey = Annotated[StrictInt | str, Field(description="数字 ID 或工单编号，例如 DEF-0001。")]
AttachmentId = Annotated[StrictInt, Field(gt=0, lt=10 ** 15)]
DefectStatus = Literal["actionable", "open", "in_progress", "review", "closed", "all"]
PageLimit = Annotated[int, Field(ge=1, le=50)]
PageCursor = Annotated[int, Field(ge=0, lt=10 ** 15, description="上页返回的 next_after_id。")]
RepairSummary = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]
Verification = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]


class McpProject(ItemId):
    name: str
    code: str


class McpDefect(ItemId):
    title: str
    status: str
    environment: str
    assignee_name: str | None
    updated_at: UtcTimestamp

    @computed_field
    @property
    def number(self) -> str:
        return f"DEF-{self.id:04d}"


class McpProjectPage(BaseModel):
    projects: list[McpProject]
    next_after_id: int | None


class McpDefectPage(BaseModel):
    project: McpProject
    defects: list[McpDefect]
    next_after_id: int | None
