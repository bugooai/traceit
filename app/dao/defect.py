from collections import defaultdict

from sqlalchemy import func, select
from sqlalchemy.engine import Connection

from app.dao.directory import update_item
from app.models.work_item import (
    defect_comment_images, defect_comments, defect_images, defect_transitions, defects, projects, users,
)


DETAILS = (
    select(
        defects,
        projects.c.name.label("project_name"),
        projects.c.code.label("project_code"),
        users.c.name.label("assignee_name"),
    )
    .join(projects, projects.c.id == defects.c.project_id)
    .outerjoin(users, users.c.id == defects.c.assignee_id)
)


def list_defects(connection: Connection):
    return connection.execute(
        DETAILS.order_by(defects.c.updated_at.desc(), defects.c.id.desc())
    ).mappings().all()


def list_project_defects(connection: Connection, project_id: int, statuses: tuple[str, ...], after_id: int, limit: int):
    statement = (
        select(
            defects.c.id, defects.c.title, defects.c.status, defects.c.environment,
            users.c.name.label("assignee_name"), defects.c.updated_at,
        )
        .outerjoin(users, users.c.id == defects.c.assignee_id)
        .where(defects.c.project_id == project_id, defects.c.id > after_id)
    )
    if statuses:
        statement = statement.where(defects.c.status.in_(statuses))
    return connection.execute(statement.order_by(defects.c.id).limit(limit)).mappings().all()


def scoped_defect(statement, defect_id: int, project_id: int | None):
    statement = statement.where(defects.c.id == defect_id)
    if project_id is not None:
        statement = statement.where(defects.c.project_id == project_id)
    return statement


def list_comments(connection: Connection, defect_id: int) -> list[dict]:
    comments = connection.execute(
        select(defect_comments)
        .where(defect_comments.c.defect_id == defect_id)
        .order_by(defect_comments.c.id)
    ).mappings().all()
    if not comments:
        return []
    images = connection.execute(
        select(defect_comment_images.c.id, defect_comment_images.c.comment_id, defect_comment_images.c.name)
        .join(defect_comments)
        .where(defect_comments.c.defect_id == defect_id)
        .order_by(defect_comment_images.c.id)
    ).mappings()
    grouped_images = defaultdict(list)
    for image in images:
        grouped_images[image["comment_id"]].append({"id": image["id"], "name": image["name"]})
    return [{**comment, "images": grouped_images[comment["id"]]} for comment in comments]


def get_detail(connection: Connection, defect_id: int, project_id: int | None = None) -> dict | None:
    row = connection.execute(scoped_defect(DETAILS, defect_id, project_id)).mappings().one_or_none()
    if row is None:
        return None
    history = (
        select(
            defect_transitions.c.from_status, defect_transitions.c.to_status,
            defect_transitions.c.actor, defect_transitions.c.created_at, defect_transitions.c.note,
        )
        .where(defect_transitions.c.defect_id == defect_id)
        .order_by(defect_transitions.c.id.desc())
    )
    images = (
        select(defect_images.c.id, defect_images.c.field, defect_images.c.name)
        .where(defect_images.c.defect_id == defect_id)
        .order_by(defect_images.c.id)
    )
    return {
        **row,
        "history": connection.execute(history).mappings().all(),
        "comments": list_comments(connection, defect_id),
        "images": connection.execute(images).mappings().all(),
    }


def get_image(connection: Connection, defect_id: int, image_id: int, project_id: int | None = None):
    statement = (
        select(defect_images.c.media_type, defect_images.c.data)
        .select_from(defect_images.join(defects))
        .where(defect_images.c.id == image_id)
    )
    return connection.execute(scoped_defect(statement, defect_id, project_id)).one_or_none()


def get_comment_image(
    connection: Connection, defect_id: int, comment_id: int, image_id: int, project_id: int | None = None,
):
    statement = (
        select(defect_comment_images.c.media_type, defect_comment_images.c.data)
        .select_from(defect_comment_images.join(defect_comments).join(defects))
        .where(defect_comment_images.c.comment_id == comment_id, defect_comment_images.c.id == image_id)
    )
    return connection.execute(scoped_defect(statement, defect_id, project_id)).one_or_none()


def remove_images(connection: Connection, defect_id: int, ids: list[int]) -> None:
    connection.execute(defect_images.delete().where(
        defect_images.c.defect_id == defect_id, defect_images.c.id.in_(ids),
    ))


def count_images(connection: Connection, defect_id: int) -> int:
    return connection.scalar(select(func.count()).select_from(defect_images).where(defect_images.c.defect_id == defect_id))


def insert_images(connection: Connection, defect_id: int, images: list[dict]) -> None:
    connection.execute(defect_images.insert().values(defect_id=defect_id), images)


def record_comment(connection: Connection, defect_id: int, author: str, body: str, source: str) -> int:
    statement = defect_comments.insert().values(defect_id=defect_id, author=author, body=body, source=source)
    return connection.execute(statement.returning(defect_comments.c.id)).scalar_one()


def insert_comment_images(connection: Connection, comment_id: int, images: list[dict]) -> None:
    connection.execute(defect_comment_images.insert().values(comment_id=comment_id), images)


def lock_status(connection: Connection, defect_id: int, project_id: int | None = None) -> str | None:
    statement = scoped_defect(select(defects.c.status), defect_id, project_id).with_for_update()
    return connection.scalar(statement)


def update_defect(connection: Connection, defect_id: int, values: dict) -> bool:
    return update_item(connection, defects, defect_id, {**values, "updated_at": func.statement_timestamp()})


def record_transition(
    connection: Connection, defect_id: int, previous: str | None, target: str, actor: str
) -> None:
    connection.execute(
        defect_transitions.insert().values(
            defect_id=defect_id, from_status=previous, to_status=target,
            actor=actor, created_at=func.statement_timestamp(),
        )
    )
