from collections.abc import Awaitable, Callable
from typing import Annotated

from fastapi import Depends, Path, Request, Response
from fastapi.routing import APIRoute

from app.common.error_code import ApiError


MAX_BODY_BYTES = 65536


def parse_item_key(item_id: Annotated[str, Path(pattern=r"^[1-9][0-9]{0,14}$")]) -> int:
    return int(item_id)


ItemKey = Annotated[int, Depends(parse_item_key)]


class JsonRoute(APIRoute):
    max_body_bytes = MAX_BODY_BYTES

    def get_route_handler(self) -> Callable[[Request], Awaitable[Response]]:
        handler = super().get_route_handler()

        async def handle(request: Request) -> Response:
            if self.body_field:
                content_type = request.headers.get("content-type", "").partition(";")[0].strip().lower()
                if content_type != "application/json":
                    raise ApiError(415, "请提交 JSON 数据。")
                try:
                    length = int(request.headers.get("content-length", "0"))
                except ValueError:
                    raise ApiError(400, "提交的数据格式有误。") from None
                if length <= 0:
                    raise ApiError(400, "提交的数据格式有误。")
                if length > self.max_body_bytes:
                    received = 0
                    async for chunk in request.stream():
                        received += len(chunk)
                        if received > self.max_body_bytes:
                            break
                    raise ApiError(413, "提交内容过长。")
            return await handler(request)

        return handle
