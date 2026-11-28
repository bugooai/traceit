from base64 import b64decode
from io import BytesIO

from PIL import Image
from sqlalchemy.engine import Connection

from app.common.defect_images import MAX_IMAGE_BYTES, MAX_IMAGES
from app.common.error_code import ApiError
from app.common.workflow import STATUS_FLOW
from app.core.database.engine import Database
from app.dao import defect as dao
from app.dao.directory import delete_item, insert_item, reference_exists
from app.models.work_item import defects, projects, users
from app.schemas.defect import CommentInput, DefectInput, ImageUpload, TransitionInput
from app.services.directory import require_project


IMAGE_TYPES = {"PNG": "image/png", "JPEG": "image/jpeg", "GIF": "image/gif", "WEBP": "image/webp"}
MAX_IMAGE_PIXELS = 32_000_000


def prepare_image(upload: ImageUpload) -> dict:
    try:
        data = b64decode(upload.data, validate=True)
    except ValueError:
        raise ApiError(400, "图片数据格式有误。") from None
    if not data or len(data) > MAX_IMAGE_BYTES:
        raise ApiError(400, "单张图片不能超过 2 MB。")
    try:
        with Image.open(BytesIO(data), formats=tuple(IMAGE_TYPES)) as image:
            if image.width * image.height > MAX_IMAGE_PIXELS:
                raise ApiError(400, "图片分辨率过高，请缩小后再插入。")
            media_type = IMAGE_TYPES[image.format]
            image.load()
    except (OSError, SyntaxError, ValueError, Image.DecompressionBombError):
        raise ApiError(400, "请插入有效的 PNG、JPEG、GIF 或 WebP 图片。") from None
    return {"name": upload.name, "media_type": media_type, "data": data}


def validate_references(connection: Connection, payload: DefectInput) -> None:
    if not reference_exists(connection, projects, payload.project_id):
        raise ApiError(400, "所选项目已不存在。")
    if payload.assignee_id is not None and not reference_exists(connection, users, payload.assignee_id):
        raise ApiError(400, "所选处理人已不存在。")


def get_detail(connection: Connection, item_id: int, project_id: int | None = None) -> dict:
    detail = dao.get_detail(connection, item_id, project_id)
    if detail is None:
        message = "指定项目中找不到该缺陷。" if project_id is not None else "找不到该缺陷。"
        raise ApiError(404, message)
    return detail


def detail(database: Database, item_id: int, *, project_code: str | None = None) -> dict:
    with database.transaction(read_only=True) as connection:
        project_id = require_project(connection, project_code)["id"] if project_code is not None else None
        return get_detail(connection, item_id, project_id)


def list_for_project(database: Database, project_code: str, statuses: tuple[str, ...], after_id: int, limit: int):
    with database.transaction(read_only=True) as connection:
        project = require_project(connection, project_code)
        rows = dao.list_project_defects(connection, project["id"], statuses, after_id, limit)
        return project, rows


def create(database: Database, payload: DefectInput, *, actor: str) -> dict:
    images = [{**prepare_image(upload), "field": upload.field} for upload in payload.images]
    with database.transaction() as connection:
        validate_references(connection, payload)
        item_id = insert_item(connection, defects, payload.model_dump(exclude={"images", "remove_image_ids"}))
        if images:
            dao.insert_images(connection, item_id, images)
        dao.record_transition(connection, item_id, None, "open", actor)
        return {"id": item_id}


def update(database: Database, item_id: int, payload: DefectInput) -> dict:
    images = [{**prepare_image(upload), "field": upload.field} for upload in payload.images]
    with database.transaction() as connection:
        validate_references(connection, payload)
        values = payload.model_dump(exclude={"images", "remove_image_ids"}, exclude_unset=True)
        values.setdefault("assignee_id", payload.assignee_id)
        if not dao.update_defect(connection, item_id, values):
            raise ApiError(404, "找不到该记录。")
        if payload.remove_image_ids:
            dao.remove_images(connection, item_id, payload.remove_image_ids)
        if images:
            if dao.count_images(connection, item_id) + len(images) > MAX_IMAGES:
                raise ApiError(400, f"每个缺陷最多插入 {MAX_IMAGES} 张图片。")
            dao.insert_images(connection, item_id, images)
        return {"id": item_id}


def image(
    database: Database, item_id: int, image_id: int, *,
    comment_id: int | None = None, project_code: str | None = None,
) -> tuple[str, bytes]:
    with database.transaction(read_only=True) as connection:
        project_id = require_project(connection, project_code)["id"] if project_code is not None else None
        if comment_id is None:
            row = dao.get_image(connection, item_id, image_id, project_id)
        else:
            row = dao.get_comment_image(connection, item_id, comment_id, image_id, project_id)
        if row is None:
            raise ApiError(404, "找不到该图片。")
        return row.media_type, bytes(row.data)


def delete(database: Database, item_id: int) -> dict:
    with database.transaction() as connection:
        if not delete_item(connection, defects, item_id):
            raise ApiError(404, "找不到该记录。")
        return {"id": item_id}


def add_comment(database: Database, item_id: int, author: str, payload: CommentInput) -> dict:
    images = [prepare_image(upload) for upload in payload.images]
    with database.transaction() as connection:
        if dao.lock_status(connection, item_id) is None:
            raise ApiError(404, "找不到该缺陷。")
        comment_id = dao.record_comment(connection, item_id, author, payload.body or "", "web")
        if images:
            dao.insert_comment_images(connection, comment_id, images)
        dao.update_defect(connection, item_id, {})
        return get_detail(connection, item_id)


def transition(
    database: Database,
    item_id: int,
    payload: TransitionInput,
    *,
    actor: str,
    project_code: str | None = None,
    repair_comment: str | None = None,
) -> dict:
    with database.transaction() as connection:
        project_id = require_project(connection, project_code)["id"] if project_code is not None else None
        current = dao.lock_status(connection, item_id, project_id)
        if current is None:
            message = "指定项目中找不到该缺陷。" if project_id is not None else "找不到该缺陷。"
            raise ApiError(404, message)
        if payload.from_status != current:
            raise ApiError(409, "缺陷状态已更新，请按当前状态操作。")
        target = payload.to_status
        if not isinstance(target, str) or target not in STATUS_FLOW[current]:
            raise ApiError(400, "当前状态无法流转到所选状态。")
        dao.update_defect(connection, item_id, {"status": target})
        dao.record_transition(connection, item_id, current, target, actor)
        if repair_comment:
            dao.record_comment(connection, item_id, actor, repair_comment, "mcp")
        return get_detail(connection, item_id)
