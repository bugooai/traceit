from typing import Annotated

from fastapi import APIRouter, Path, Response

from app.common.defect_images import MAX_ENCODED_IMAGE_LENGTH, MAX_IMAGES
from app.controllers.auth import CurrentAccount
from app.core.database import MainDatabase
from app.schemas.common import ItemId
from app.schemas.defect import CommentInput, DefectDetail, DefectInput, TransitionInput
from app.services import defect
from app.utils.http import MAX_BODY_BYTES, ItemKey, JsonRoute


class DefectWriteRoute(JsonRoute):
    max_body_bytes = MAX_BODY_BYTES + MAX_IMAGES * MAX_ENCODED_IMAGE_LENGTH


detail_router = APIRouter(route_class=JsonRoute)
write_router = APIRouter(route_class=DefectWriteRoute)
AttachmentKey = Annotated[int, Path(gt=0, lt=10 ** 15)]


def image_response(media_type: str, data: bytes) -> Response:
    return Response(data, media_type=media_type, headers={"Content-Security-Policy": "sandbox"})


@detail_router.head("/{item_id}", response_model=DefectDetail, include_in_schema=False)
@detail_router.get("/{item_id}", response_model=DefectDetail)
def get_defect(item_id: ItemKey, database: MainDatabase):
    return defect.detail(database, item_id)


@write_router.post("", status_code=201, response_model=ItemId)
def create_defect(payload: DefectInput, database: MainDatabase, account: CurrentAccount):
    return defect.create(database, payload, actor=account.username)


@write_router.patch("/{item_id}", response_model=ItemId)
def update_defect(item_id: ItemKey, payload: DefectInput, database: MainDatabase):
    return defect.update(database, item_id, payload)


@detail_router.get("/{item_id}/images/{image_id}", response_class=Response)
def get_defect_image(
    item_id: ItemKey, image_id: AttachmentKey, database: MainDatabase,
) -> Response:
    return image_response(*defect.image(database, item_id, image_id))


@detail_router.get("/{item_id}/comments/{comment_id}/images/{image_id}", response_class=Response)
def get_comment_image(
    item_id: ItemKey, comment_id: AttachmentKey, image_id: AttachmentKey, database: MainDatabase,
) -> Response:
    return image_response(*defect.image(database, item_id, image_id, comment_id=comment_id))


@detail_router.delete("/{item_id}", response_model=ItemId)
def delete_defect(item_id: ItemKey, database: MainDatabase):
    return defect.delete(database, item_id)


@detail_router.post("/{item_id}/transitions", response_model=DefectDetail)
def transition_defect(item_id: ItemKey, payload: TransitionInput, database: MainDatabase, account: CurrentAccount):
    return defect.transition(database, item_id, payload, actor=account.username)


@write_router.post("/{item_id}/comments", status_code=201, response_model=DefectDetail)
def create_comment(item_id: ItemKey, payload: CommentInput, database: MainDatabase, account: CurrentAccount):
    return defect.add_comment(database, item_id, account.username, payload)


router = APIRouter(tags=["缺陷"])
router.include_router(detail_router, prefix="/defects")
router.include_router(write_router, prefix="/defects")
