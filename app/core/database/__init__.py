from typing import Annotated

from fastapi import Depends, Request

from app.core.database.engine import Database


def get_database(request: Request) -> Database:
    return request.app.state.database


MainDatabase = Annotated[Database, Depends(get_database)]
