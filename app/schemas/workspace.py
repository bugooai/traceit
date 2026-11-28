from pydantic import BaseModel

from app.schemas.defect import DefectSummary
from app.schemas.directory import ProjectSummary, UserSummary


class Workspace(BaseModel):
    projects: list[ProjectSummary]
    users: list[UserSummary]
    defects: list[DefectSummary]
