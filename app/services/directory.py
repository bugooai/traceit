from secrets import token_hex

from sqlalchemy import Table, select
from sqlalchemy.engine import Connection

from app.common.error_code import ApiError
from app.core.credentials import hash_password, normalize_username
from app.core.database.engine import Database
from app.dao import directory as dao
from app.dao.auth import create_account, delete_account
from app.models.auth import accounts
from app.models.work_item import projects, users


class DirectoryService:
    def __init__(self, table: Table) -> None:
        self.table = table

    def create(self, database: Database, values: dict) -> dict:
        with database.transaction() as connection:
            return {"id": dao.insert_item(connection, self.table, values)}

    def update(self, database: Database, item_id: int, values: dict) -> dict:
        with database.transaction() as connection:
            if not dao.update_item(connection, self.table, item_id, values):
                raise ApiError(404, "找不到该记录。")
            return {"id": item_id}

    def delete(self, database: Database, item_id: int) -> dict:
        with database.transaction() as connection:
            if not dao.delete_item(connection, self.table, item_id):
                raise ApiError(404, "找不到该记录。")
            return {"id": item_id}


class UserService(DirectoryService):
    def create(self, database: Database, values: dict) -> dict:
        attributes = values.copy()
        username = attributes.get("username")
        with database.transaction() as connection:
            if username is None:
                candidates = (
                    normalize_username(attributes["name"]),
                    normalize_username((attributes.get("email") or "").partition("@")[0]),
                )
                username = next((value for value in candidates if value and not connection.scalar(
                    select(accounts.c.username).where(accounts.c.username == value)
                )), None)
                if username is None:
                    username = "user" + token_hex(5)
            create_account(connection, username, hash_password(username))
            attributes["username"] = username
            return {"id": dao.insert_item(connection, users, attributes)}

    def update(self, database: Database, item_id: int, values: dict) -> dict:
        return super().update(database, item_id, {key: value for key, value in values.items() if key != "username"})

    def delete(self, database: Database, item_id: int) -> dict:
        with database.transaction() as connection:
            username = connection.execute(
                users.delete().where(users.c.id == item_id).returning(users.c.username)
            ).scalar_one_or_none()
            if username is None:
                raise ApiError(404, "找不到该记录。")
            delete_account(connection, username)
            return {"id": item_id}


project_service = DirectoryService(projects)
user_service = UserService(users)


def require_project(connection: Connection, code: str):
    project = dao.find_project(connection, code)
    if project is None:
        raise ApiError(404, f"找不到项目 {code}，请先查询项目代号。")
    return project


def search_projects(database: Database, query: str, after_id: int, limit: int):
    with database.transaction(read_only=True) as connection:
        return dao.list_projects(connection, query.strip(), after_id, limit)
