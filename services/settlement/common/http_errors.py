from fastapi import HTTPException


def failure(status: int, code: str, message: str, **details: object) -> HTTPException:
    return HTTPException(status, detail={"code": code, "message": message, **details})
