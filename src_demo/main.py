import argparse
import secrets
import sqlite3
import time
from pathlib import Path
from typing import Annotated
from uuid import UUID

import banking
import uvicorn
from config import BANK_CODE_PATTERN, DIRECTORY, get_settings
from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, StrictInt, StringConstraints
from security import hash_password, token_hash, verify_password
from store import connect, seed
from switching import router as switching_router

app = FastAPI(title="Ngân hàng demo", docs_url=None, redoc_url=None, openapi_url=None)
app.include_router(switching_router)
app.mount("/static", StaticFiles(directory=DIRECTORY / "web"), name="static")
COOKIE = "bank_demo_session"
DUMMY_PASSWORD = hash_password("dummy-password-for-timing")
type Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class Login(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: Text = Field(max_length=64)
    password: str = Field(min_length=1, max_length=128)


class Transfer(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_id: UUID
    account_id: StrictInt = Field(gt=0)
    destination_bank: str = Field(pattern=BANK_CODE_PATTERN)
    destination_number: Text = Field(max_length=34)
    recipient_name: Text = Field(max_length=140)
    amount: StrictInt = Field(gt=0, le=999_999_999_999)
    memo: Annotated[str, StringConstraints(strip_whitespace=True)] = Field(default="", max_length=140)


@app.middleware("http")
async def protect_browser(request: Request, call_next):
    origin = request.headers.get("origin")
    if request.method not in {"GET", "HEAD"} and origin and origin != str(request.base_url).rstrip("/"):
        return JSONResponse(status_code=403, content={"detail": "Nguồn yêu cầu không hợp lệ."})
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Content-Security-Policy"] = "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
    return response


@app.exception_handler(sqlite3.Error)
async def database_failure(request: Request, error: sqlite3.Error) -> JSONResponse:
    return JSONResponse(status_code=503, content={"detail": "Kho demo chưa sẵn sàng. Hãy kiểm tra seed hoặc tải lại lịch sử trước khi gửi lại."})


def current_user(request: Request) -> dict:
    token = request.cookies.get(COOKIE, "")
    with connect() as connection:
        row = connection.execute(
            "SELECT u.id, u.username, u.name, s.csrf FROM sessions s JOIN users u ON u.id=s.user_id WHERE s.token_hash=? AND s.expires_at>?",
            (token_hash(token), int(time.time())),
        ).fetchone()
    if row is None:
        raise HTTPException(401, "Vui lòng đăng nhập.")
    user = {**dict(row), "bank": get_settings().bank_code}
    if request.method != "GET" and not secrets.compare_digest(request.headers.get("X-CSRF-Token", "").encode(), user["csrf"].encode()):
        raise HTTPException(403, "Phiên gửi yêu cầu không hợp lệ.")
    return user


type User = Annotated[dict, Depends(current_user)]


@app.get("/")
def index() -> FileResponse:
    return FileResponse(Path(DIRECTORY / "web/index.html"))


@app.get("/api/bank")
def bank() -> dict:
    settings = get_settings()
    return {
        "code": settings.bank_code,
        "name": settings.bank_name,
        "counterparties": [b for b in settings.counterparty_banks if b != settings.bank_code],
    }


@app.post("/api/login")
def login(data: Login, request: Request, response: Response) -> dict:
    # 1. Xác minh người dùng của chính ngân hàng này bằng mật khẩu scrypt.
    with connect(write=True) as connection:
        row = connection.execute("SELECT * FROM users WHERE username=?", (data.username,)).fetchone()
        if not verify_password(data.password, row["password_hash"] if row else DUMMY_PASSWORD) or row is None:
            raise HTTPException(401, "Tên đăng nhập hoặc mật khẩu không đúng.")
        # 2. Đổi phiên, lưu hash token phía server và đặt cookie HttpOnly.
        connection.execute(
            "DELETE FROM sessions WHERE token_hash=? OR expires_at<=?", (token_hash(request.cookies.get(COOKIE, "")), int(time.time()))
        )
        token, csrf = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
        connection.execute("INSERT INTO sessions VALUES (?, ?, ?, ?)", (token_hash(token), row["id"], csrf, int(time.time()) + 28800))
    response.set_cookie(COOKIE, token, httponly=True, secure=get_settings().secure_cookie, samesite="strict", max_age=28800)
    return {"id": row["id"], "bank": get_settings().bank_code, "name": row["name"], "csrf": csrf}


@app.get("/api/session")
def session(user: User) -> dict:
    return user


@app.post("/api/logout")
def logout(user: User, request: Request, response: Response) -> dict:
    with connect(write=True) as connection:
        connection.execute("DELETE FROM sessions WHERE token_hash=?", (token_hash(request.cookies.get(COOKIE, "")),))
    response.delete_cookie(COOKIE, secure=get_settings().secure_cookie, httponly=True, samesite="strict")
    return {"logged_out": True}


@app.get("/api/accounts")
def accounts(user: User) -> list[dict]:
    return banking.accounts(user["id"])


@app.get("/api/incoming")
def incoming(user: User) -> list[dict]:
    return banking.incoming(user["id"])


@app.get("/api/transfers")
def transfers(user: User) -> list[dict]:
    return banking.transfers(user["id"])


@app.post("/api/transfers")
def transfer(data: Transfer, user: User) -> dict:
    return banking.create_transfer(user, {**data.model_dump(), "request_id": str(data.request_id)})


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", action="store_true", help="Tạo dữ liệu demo, không ghi đè dữ liệu cũ.")
    arguments = parser.parse_args()
    if arguments.seed:
        seed()
        print("Đã seed kho ngân hàng demo riêng; không thay đổi database NAPAS.")
    else:
        settings = get_settings()
        uvicorn.run(app, host=settings.host, port=settings.port)
