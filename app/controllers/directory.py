from fastapi import APIRouter

from app.core.database import MainDatabase
from app.schemas.common import ItemId
from app.schemas.directory import ProjectInput, UserInput
from app.services.directory import project_service, user_service
from app.utils.http import ItemKey, JsonRoute


router = APIRouter(route_class=JsonRoute)


@router.post("/projects", status_code=201, response_model=ItemId, tags=["项目"])
def create_project(payload: ProjectInput, database: MainDatabase):
    return project_service.create(database, payload.model_dump())


@router.patch("/projects/{item_id}", response_model=ItemId, tags=["项目"])
def update_project(item_id: ItemKey, payload: ProjectInput, database: MainDatabase):
    return project_service.update(database, item_id, payload.model_dump())


@router.delete("/projects/{item_id}", response_model=ItemId, tags=["项目"])
def delete_project(item_id: ItemKey, database: MainDatabase):
    return project_service.delete(database, item_id)


@router.post("/users", status_code=201, response_model=ItemId, tags=["用户"])
def create_user(payload: UserInput, database: MainDatabase):
    return user_service.create(database, payload.model_dump())


@router.patch("/users/{item_id}", response_model=ItemId, tags=["用户"])
def update_user(item_id: ItemKey, payload: UserInput, database: MainDatabase):
    return user_service.update(database, item_id, payload.model_dump())


@router.delete("/users/{item_id}", response_model=ItemId, tags=["用户"])
def delete_user(item_id: ItemKey, database: MainDatabase):
    return user_service.delete(database, item_id)
