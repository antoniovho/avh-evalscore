# syntax=docker/dockerfile:1.7
# Evalscore API image: locked dependencies, production runtime, non-root user.
FROM ghcr.io/astral-sh/uv:0.10.6 AS uv

FROM python:3.12.12-slim AS build
COPY --from=uv /uv /bin/uv
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    UV_PROJECT_ENVIRONMENT=/opt/venv
WORKDIR /src
COPY pyproject.toml uv.lock ./
COPY generated/avh_evalscore_server generated/avh_evalscore_server
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-install-project --no-editable \
        --no-install-package pytest \
        --no-install-package pytest-asyncio \
        --no-install-package pytest-repeat \
        --no-install-package pytest-rerunfailures \
        --no-install-package pytest-xdist
COPY README.md alembic.ini ./
COPY evalscore evalscore
COPY migrations migrations
# Local packages keep their version between changes, so force rebuilding them
# instead of reusing a wheel from the uv cache.
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-editable \
        --reinstall-package avh-evalscore --reinstall-package avh-evalscore-server \
        --no-install-package pytest \
        --no-install-package pytest-asyncio \
        --no-install-package pytest-repeat \
        --no-install-package pytest-rerunfailures \
        --no-install-package pytest-xdist

FROM python:3.12.12-slim AS runtime
RUN groupadd --system --gid 10001 evalscore \
    && useradd --system --uid 10001 --gid evalscore --home-dir /app --no-create-home evalscore
WORKDIR /app
COPY --from=build /opt/venv /opt/venv
COPY --from=build /src/alembic.ini /app/alembic.ini
COPY --from=build /src/migrations /app/migrations
# DeepEval keeps a small working directory (.deepeval) relative to the process.
RUN chown evalscore:evalscore /app
ENV PATH=/opt/venv/bin:$PATH \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    DEEPEVAL_TELEMETRY_OPT_OUT=YES
USER 10001:10001
EXPOSE 8080
HEALTHCHECK --interval=15s --timeout=3s --start-period=20s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health/live', timeout=2)"]
CMD ["uvicorn", "evalscore.main:create_application", "--factory", "--host", "0.0.0.0", "--port", "8080"]
