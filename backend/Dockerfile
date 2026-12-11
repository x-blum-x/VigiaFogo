# syntax=docker/dockerfile:1

# ---------- base: Python + uv + dependências de runtime ----------
FROM python:3.12-slim AS base

COPY --from=ghcr.io/astral-sh/uv:0.8.0 /uv /usr/local/bin/uv

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_COMPILE_BYTECODE=1 \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    PATH="/opt/venv/bin:$PATH" \
    PYTHONPATH=/app/src

WORKDIR /app

# Copia só os manifestos primeiro para aproveitar o cache de camadas.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-install-project --no-dev

# ---------- dev: + dependências de teste; código entra por volume ----------
FROM base AS dev

RUN uv sync --frozen --no-install-project

COPY . .
RUN chmod +x scripts/entrypoint.sh

EXPOSE 8000
ENTRYPOINT ["sh", "scripts/entrypoint.sh"]
CMD ["uvicorn", "vigiafogo.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload", "--reload-dir", "src"]

# ---------- prod: imagem enxuta, sem root, sem reload ----------
FROM base AS prod

RUN useradd --create-home --uid 10001 app
COPY --chown=app:app src ./src
COPY --chown=app:app migrations ./migrations
COPY --chown=app:app alembic.ini ./
COPY --chown=app:app scripts ./scripts
USER app

EXPOSE 8000
ENTRYPOINT ["sh", "scripts/entrypoint.sh"]
CMD ["uvicorn", "vigiafogo.main:app", "--host", "0.0.0.0", "--port", "8000"]
