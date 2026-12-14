# Image của một ngân hàng thành viên (src_demo); không chứa mã NAPAS, chỉ gọi NAPAS qua HTTP.
# 1. Build giao diện React (src_demo/ui) thành tệp tĩnh; image chạy không cần Node.
FROM node:24-bookworm-slim AS ui
WORKDIR /ui
COPY src_demo/ui/package.json src_demo/ui/package-lock.json ./
RUN npm ci
COPY src_demo/ui ./
RUN npm run build -- --outDir /web

# 2. Image chạy ngân hàng: FastAPI phục vụ bản build tại "/" và "/static".
FROM python:3.12-slim-bookworm
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/
WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 PYTHONUNBUFFERED=1 PYTHONIOENCODING=utf-8
COPY pyproject.toml uv.lock ./
COPY services/gateway/pyproject.toml ./services/gateway/
COPY services/participants/pyproject.toml ./services/participants/
COPY services/switching/pyproject.toml ./services/switching/
COPY services/settlement/pyproject.toml ./services/settlement/
COPY src_demo ./src_demo
COPY --from=ui /web ./src_demo/web
RUN uv sync --locked --package napas-bank-demo --no-dev --no-install-project
RUN useradd --create-home bank && mkdir /data /keys && chown bank /data /keys
USER bank
ENV PATH=/app/.venv/bin:$PATH
WORKDIR /app/src_demo
