from app.core.database.engine import Database
from app.dao.defect import list_defects
from app.dao.directory import list_items
from app.models.work_item import defects, projects, users


def load(database: Database) -> dict:
    with database.transaction(read_only=True) as connection:
        return {
            "projects": list_items(connection, projects, defects.c.project_id),
            "users": list_items(connection, users, defects.c.assignee_id),
            "defects": list_defects(connection),
        }
