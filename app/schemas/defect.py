from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, Field, ValidationInfo, field_validator, model_validator

from app.common.defect_images import MAX_ENCODED_IMAGE_LENGTH, MAX_IMAGES, ImageField
from app.common.error_code import ApiError
from app.schemas.common import ItemId, UtcTimestamp, text_field


def optional_text(label: str, limit: int) -> BeforeValidator:
    clean = text_field(label, limit, optional=True)
    return BeforeValidator(lambda value: None if value is None else clean(value))


class ImageUpload(BaseModel):
    name: Annotated[str, BeforeValidator(text_field("图片名称", 255))]
    data: Annotated[str, Field(min_length=4, max_length=MAX_ENCODED_IMAGE_LENGTH)]


class DefectImageUpload(ImageUpload):
    field: ImageField


class ImageSummary(ItemId):
    name: str


class DefectImage(ImageSummary):
    field: ImageField


class DefectInput(BaseModel):
    title: Annotated[str, BeforeValidator(text_field("缺陷标题", 120))]
    reproduction_steps: Annotated[str | None, optional_text("复现步骤", 5000)] = None
    expected_result: Annotated[str | None, optional_text("预期结果", 5000)] = None
    actual_result: Annotated[str | None, optional_text("实际结果", 5000)] = None
    project_id: int
    assignee_id: int | None = None
    environment: Annotated[str, BeforeValidator(text_field("环境", 40))]
    images: list[DefectImageUpload] = Field(default_factory=list, max_length=MAX_IMAGES)
    remove_image_ids: list[Annotated[int, Field(strict=True, gt=0, lt=10 ** 15)]] = Field(
        default_factory=list, max_length=MAX_IMAGES,
    )

    @model_validator(mode="before")
    @classmethod
    def reject_status(cls, value: object) -> object:
        if isinstance(value, dict) and "status" in value:
            raise ApiError(400, "请使用状态流转操作更新状态。")
        return value

    @field_validator("project_id", "assignee_id", mode="before")
    @classmethod
    def validate_reference(cls, value: object, info: ValidationInfo) -> object:
        assignee = info.field_name == "assignee_id"
        if assignee and value is None:
            return None
        if type(value) is not int or not 0 < value < 10 ** 15:
            label = "处理人" if assignee else "项目"
            raise ApiError(400, f"请选择有效的{label}。")
        return value


class TransitionInput(BaseModel):
    from_status: object = None
    to_status: object = None


class CommentInput(BaseModel):
    body: Annotated[str | None, optional_text("评论", 5000)] = None
    images: list[ImageUpload] = Field(default_factory=list, max_length=MAX_IMAGES)

    @model_validator(mode="after")
    def require_content(self) -> "CommentInput":
        if not self.body and not self.images:
            raise ApiError(400, "请填写评论或插入图片。")
        return self


class DefectComment(ItemId):
    author: str
    source: Literal["web", "mcp"]
    body: str
    created_at: UtcTimestamp
    images: list[ImageSummary] = Field(default_factory=list)


class DefectSummary(ItemId):
    title: str
    reproduction_steps: str | None
    expected_result: str | None
    actual_result: str | None
    project_id: int
    assignee_id: int | None
    environment: str
    status: str
    created_at: UtcTimestamp
    updated_at: UtcTimestamp
    project_name: str
    project_code: str
    assignee_name: str | None


class TransitionRecord(BaseModel):
    from_status: str | None
    to_status: str
    actor: str | None = None
    created_at: UtcTimestamp
    note: str | None = None


class DefectDetail(DefectSummary):
    history: list[TransitionRecord]
    comments: list[DefectComment]
    images: list[DefectImage] = Field(default_factory=list)
