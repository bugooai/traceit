from sqlalchemy import Table, func, select
from sqlalchemy.engine import Connection

from app.models.work_item import defects, projects


def list_items(connection: Connection, table: Table, reference_column):
    count = select(func.count()).where(reference_column == table.c.id).scalar_subquery()
    return connection.execute(
        select(table, count.label("defect_count")).order_by(table.c.id.desc())
    ).mappings().all()


def find_project(connection: Connection, code: str):
    return connection.execute(
        select(projects).where(func.lower(projects.c.code) == code.lower())
    ).mappings().one_or_none()


def list_projects(connection: Connection, query: str, after_id: int, limit: int):
    statement = select(projects).where(projects.c.id > after_id)
    if query:
        statement = statement.where(
            func.lower(projects.c.code).contains(query.lower(), autoescape=True)
            | func.lower(projects.c.name).contains(query.lower(), autoescape=True)
        )
    return connection.execute(statement.order_by(projects.c.id).limit(limit)).mappings().all()


def reference_exists(connection: Connection, table: Table, item_id: int) -> bool:
    statement = select(table.c.id).where(table.c.id == item_id).with_for_update(read=True, key_share=True)
    return connection.scalar(statement) is not None


def insert_item(connection: Connection, table: Table, values: dict) -> int:
    return connection.execute(table.insert().values(values).returning(table.c.id)).scalar_one()


def update_item(connection: Connection, table: Table, item_id: int, values: dict) -> bool:
    statement = table.update().where(table.c.id == item_id).values(values)
    return bool(connection.execute(statement).rowcount)


def delete_item(connection: Connection, table: Table, item_id: int) -> bool:
    return bool(connection.execute(table.delete().where(table.c.id == item_id)).rowcount)
