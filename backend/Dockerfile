# The store's API and its background worker. One image, two roles: see entrypoint.sh.
FROM python:3.13-slim AS build
WORKDIR /app
RUN pip install --no-cache-dir --root-user-action=ignore "uv>=0.9,<1"
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

FROM python:3.13-slim
ENV PATH=/app/.venv/bin:$PATH PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 MEDIA_DIR=/data/media
WORKDIR /app
# pip is only for installing packages. Without it, an intruder has one tool less, and its own known problems are gone too.
RUN python -m pip uninstall -q -y --root-user-action=ignore setuptools wheel pip; rm -rf /usr/local/lib/python3.13/ensurepip \
 && useradd --system --uid 10001 --home /app shop && mkdir -p /data/media && chown -R shop /data
COPY --from=build /app/.venv .venv
COPY alembic.ini entrypoint.sh ./
COPY alembic alembic
COPY app app
RUN chmod 0755 entrypoint.sh
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=40s CMD ["python", "-m", "app.health"]
ENTRYPOINT ["./entrypoint.sh"]
CMD ["all"]
