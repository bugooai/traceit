from fastapi import APIRouter

from app.core.database import MainDatabase
from app.schemas.workspace import Workspace
from app.services import workspace


router = APIRouter(tags=["工作区"])


@router.head("/workspace", response_model=Workspace, include_in_schema=False)
@router.get("/workspace", response_model=Workspace)
def get_workspace(database: MainDatabase):
    return workspace.load(database)
