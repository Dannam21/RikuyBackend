from fastapi import HTTPException
from pydantic import BaseModel


class ErrorDetail(BaseModel):
    code: str


class ErrorResponse(BaseModel):
    detail: ErrorDetail


def api_error(status: int, code: str) -> HTTPException:
    headers = {"WWW-Authenticate": "Bearer"} if status == 401 else None
    return HTTPException(status, {"code": code}, headers=headers)
