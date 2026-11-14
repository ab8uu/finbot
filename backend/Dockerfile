# Backend image: one image, two roles (api by default; worker via command).
FROM python:3.12.13-slim AS build
COPY --from=ghcr.io/astral-sh/uv:0.11.12 /uv /bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /app
# Dependencies first, so source edits do not invalidate the dependency layer.
COPY pyproject.toml uv.lock .python-version ./
RUN uv sync --frozen --no-dev --no-install-project
COPY src ./src
COPY alembic ./alembic
COPY alembic.ini ./
# The curated tax-law corpus the knowledge base is published from (UC-12).
COPY corpus ./corpus
RUN uv sync --frozen --no-dev

FROM python:3.12.13-slim AS runtime
# PaddlePaddle needs OpenMP; OpenCV (pulled in by PaddleOCR) needs libGL and GLib.
# The base image lags Debian's security fixes; they are taken at build time (M6 image scan).
RUN apt-get update \
    && apt-get upgrade --yes \
    && apt-get install --yes --no-install-recommends libgomp1 libgl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*
RUN useradd --create-home --uid 10001 finbot \
    && mkdir -p /data/blobs /data/llm /home/finbot/.cache /home/finbot/.paddlex \
    && chown -R finbot:finbot /data /home/finbot
WORKDIR /app
COPY --from=build --chown=finbot:finbot /app /app
ENV PATH="/app/.venv/bin:${PATH}" PYTHONUNBUFFERED=1
USER finbot
EXPOSE 8000
CMD ["uvicorn", "finbot.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
