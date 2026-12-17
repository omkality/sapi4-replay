ARG PYTHON_BASE=python:3.12.16-slim-bookworm@sha256:44cf1793efa7c7a476bb0f2cff81443f4a072c90c1cb127e2924933daa3e8c64

FROM ${PYTHON_BASE} AS dependencies
WORKDIR /service
COPY pyproject.toml uv.lock ./
RUN pip install --no-cache-dir uv==0.9.21 \
    && uv sync --frozen --only-group api --no-install-project --no-cache

FROM ${PYTHON_BASE}
RUN apt-get update && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /service
ENV PATH="/service/.venv/bin:${PATH}" PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 REPLAY_EXTENDED=1
ENV REPLAY_SOCKET=/ipc/replay.sock
COPY --from=dependencies /service/.venv /service/.venv
COPY app/ /service/app/
USER 10001:10001
CMD ["granian", "--interface", "asgi", "app.main:app"]
