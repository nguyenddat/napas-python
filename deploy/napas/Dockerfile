# Image của hệ thống NAPAS: gateway, participants, switching, settlement và migration; không chứa mã ngân hàng thành viên.
FROM python:3.12-slim-bookworm
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/
WORKDIR /app
# PYTHONFAULTHANDLER: lỗi native (segfault) in stack Python ra log trước khi tiến trình chết, phục vụ điều tra sự cố.
ENV UV_COMPILE_BYTECODE=1 PYTHONUNBUFFERED=1 PYTHONIOENCODING=utf-8 PYTHONFAULTHANDLER=1
COPY pyproject.toml uv.lock ./
COPY database ./database
COPY services ./services
COPY ops/napas ./ops/napas
COPY demo/src_bank/pyproject.toml ./demo/src_bank/
# Workspace cài đủ dependency của bốn service NAPAS; demo/src_bank chỉ có pyproject để uv đọc workspace, không có mã nguồn.
RUN uv sync --locked --all-packages --group database --no-dev
RUN useradd --create-home napas && mkdir /data && chown napas /data
USER napas
ENV PATH=/app/.venv/bin:$PATH
