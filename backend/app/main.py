"""The API process: `uvicorn app.main:app`."""
import json
import logging
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import APIRouter, FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.exc import DataError, IntegrityError, OperationalError
from sqlalchemy.exc import TimeoutError as NoConnection
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from .api import account, admin, admin_crud, ai, auth, buying, pictures, shop
from .config import config
from .db import SessionLocal, engine
from .errors import ApiError
from .security import events, gate
from .security.core import check_csrf, client_ip, limiter, visitor_key

log = logging.getLogger("shop")
SAFE = {"GET", "HEAD", "OPTIONS"}
PREFIX = "/api/v1"


class JsonLog(logging.Formatter):
    """One JSON object per line. Request bodies, cookies and query strings are never logged."""

    def format(self, r: logging.LogRecord) -> str:
        out: dict[str, Any] = {"at": self.formatTime(r, "%Y-%m-%dT%H:%M:%S%z"), "level": r.levelname, "logger": r.name, "message": r.getMessage(), **getattr(r, "extra_fields", {})}
        if r.exc_info:
            out["trace"] = self.formatException(r.exc_info)
        return json.dumps(out, default=str)


def setup_logging() -> None:
    h = logging.StreamHandler()
    h.setFormatter(JsonLog() if config.is_prod else logging.Formatter("%(levelname)s %(name)s: %(message)s"))
    handlers: list[logging.Handler] = [h]
    if config.is_prod:
        from .logs_archive import DayFile
        day = DayFile()
        day.setFormatter(JsonLog())
        handlers.append(day)
    logging.basicConfig(level=logging.INFO, handlers=handlers, force=True)
    logging.getLogger("httpx").setLevel(logging.WARNING)  # its INFO lines include full URLs
    logging.getLogger("uvicorn.access").disabled = True


def error_body(code: str, message: str, details: Any = None, request_id: str = "") -> dict[str, Any]:
    return jsonable_encoder({"error": {"code": code, "message": message, "details": details, "request_id": request_id}})


async def note(request: Request, e: ApiError) -> None:
    """Keep refusals that can be an attack in the security log."""
    if level := events.REFUSALS.get(e.code):
        await run_in_threadpool(events.record, e.code, level, request)


class Guard:
    """Request id, size limit, overall limits, CSRF, security headers and the access log, in one plain ASGI layer."""

    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        request = Request(scope)
        rid, started, status = uuid.uuid4().hex[:16], time.monotonic(), 500
        scope.setdefault("state", {})["request_id"] = rid
        path, limit, seen = scope["path"], config.max_request_mb * 1024 * 1024, 0

        async def out(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                h = [(b"x-request-id", rid.encode()), (b"x-content-type-options", b"nosniff"), (b"referrer-policy", b"strict-origin-when-cross-origin"), (b"x-frame-options", b"DENY"),
                     (b"cross-origin-opener-policy", b"same-origin"), (b"x-permitted-cross-domain-policies", b"none")]
                if path.startswith(PREFIX):
                    h.append((b"content-security-policy", b"default-src 'none'; frame-ancestors 'none'"))
                    if not any(k == b"cache-control" for k, _ in message["headers"]):
                        h.append((b"cache-control", b"no-store"))
                if config.is_prod:
                    h.append((b"strict-transport-security", b"max-age=31536000; includeSubDomains"))
                message["headers"] = [*message["headers"], *h]
            await send(message)

        async def body() -> Message:
            nonlocal seen
            m = await receive()
            seen += len(m.get("body", b""))
            if seen > limit:  # a client can lie about Content-Length, so count what really arrives
                raise ApiError(413, "too_large", f"Requests can be up to {config.max_request_mb} MB.")
            return m

        try:
            length = request.headers.get("content-length", "")
            if length.isdigit() and int(length) > limit:
                raise ApiError(413, "too_large", f"Requests can be up to {config.max_request_mb} MB.")
            hook = path.startswith(PREFIX + "/webhooks/")
            if path.startswith(PREFIX) and request.headers.get("x-forwarded-for"):  # without it, the caller is our own web server
                ip = visitor_key(request)
                limiter.hit(f"all:{ip}", 900, 60)
                if request.method not in SAFE and not hook:
                    limiter.hit(f"write:{ip}", 150, 60)
            if request.method not in SAFE and path.startswith(PREFIX) and not hook:
                check_csrf(request)
            if not path.startswith(PREFIX):  # health checks and pictures do not wait
                return await self.app(scope, body, out)
            small = request.method in SAFE or (length.isdigit() and int(length) <= gate.SMALL)
            lines = (["ai"] if path.startswith(PREFIX + "/ai/") and request.method not in SAFE else []) + ([] if small else ["upload"]) + ["all"]
            source = await gate.whole(body) if small and request.method not in SAFE else body
            async with gate.turn(*lines):
                await self.app(scope, source, out)
        except ApiError as e:
            await note(request, e)
            await JSONResponse(error_body(e.code, e.message, e.details, rid), e.status, e.headers)(scope, receive, out)
        finally:
            if not path.startswith("/health"):
                log.info("%s %s %s", request.method, path, status, extra={"extra_fields": {"request_id": rid, "status": status, "ip": client_ip(request), "user_id": scope["state"].get("user_id"), "ms": round((time.monotonic() - started) * 1000)}})


@asynccontextmanager
async def lifespan(_: FastAPI):
    setup_logging()
    log.info("Starting. environment=%s razorpay=%s storage=%s", config.environment, config.razorpay_mode, config.storage_backend)
    yield
    engine.dispose()


def create_app() -> FastAPI:
    app = FastAPI(title="Botnbot store API", version="1.0.0", lifespan=lifespan, openapi_url=None if config.is_prod else f"{PREFIX}/openapi.json", docs_url=None if config.is_prod else "/docs", redoc_url=None,
                  description="Prices include GST. Sign-in uses a session cookie. Every change needs the X-CSRF-Token header, whose value comes from GET /api/v1/auth/csrf.")

    def rid(request: Request) -> str:
        return getattr(request.state, "request_id", "")

    @app.exception_handler(ApiError)
    async def api_error(request: Request, e: ApiError):
        await note(request, e)
        return JSONResponse(error_body(e.code, e.message, e.details, rid(request)), e.status, e.headers)

    @app.exception_handler(RequestValidationError)
    async def invalid(request: Request, e: RequestValidationError):
        fields = [{"field": ".".join(str(x) for x in err["loc"] if x not in ("body", "query", "path", "header")), "message": err["msg"].removeprefix("Value error, ")} for err in e.errors()]
        return JSONResponse(error_body("validation", fields[0]["message"] if len(fields) == 1 else "Please check the highlighted fields.", fields, rid(request)), 422)

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, e: HTTPException):
        text_ = {404: "That page or item could not be found.", 405: "That action is not supported here."}.get(e.status_code, "The request could not be completed.")
        return JSONResponse(error_body(f"http_{e.status_code}", text_, None, rid(request)), e.status_code, e.headers)

    @app.exception_handler(NoConnection)
    @app.exception_handler(OperationalError)
    async def db_down(request: Request, e: OperationalError | NoConnection):
        log.error("Database error", exc_info=e, extra={"extra_fields": {"request_id": rid(request)}})
        return JSONResponse(error_body("unavailable", "The store is briefly unavailable. Please try again.", None, rid(request)), 503, {"Retry-After": "5"})

    @app.exception_handler(DataError)
    async def bad_data(request: Request, e: DataError):
        """Input PostgreSQL cannot store, such as a NUL character or a number that is out of range."""
        return JSONResponse(error_body("invalid", "One of those values is not valid.", None, rid(request)), 422)

    @app.exception_handler(IntegrityError)
    async def conflict(request: Request, e: IntegrityError):
        """The database refused something that points at a missing row, or that already exists. Ordinary cases have their own message before this."""
        log.warning("The database refused a change: %s", getattr(e.orig, "diag", None) and e.orig.diag.constraint_name, extra={"extra_fields": {"request_id": rid(request)}})
        missing = getattr(e.orig, "sqlstate", "") == "23503"
        return JSONResponse(error_body("missing_reference" if missing else "conflict", "Something that this refers to does not exist, or is still in use." if missing else "That already exists, or it conflicts with something else.", None, rid(request)), 422 if missing else 409)

    @app.exception_handler(Exception)
    async def crash(request: Request, e: Exception):
        log.error("Unhandled error", exc_info=e, extra={"extra_fields": {"request_id": rid(request)}})
        return JSONResponse(error_body("server_error", "Something went wrong on our side. Please try again.", None, rid(request)), 500)

    app.add_middleware(Guard)
    api = APIRouter(prefix=PREFIX)
    for r in (auth.router, account.router, shop.router, buying.router, ai.router, pictures.router, admin_crud.router, admin.router):
        api.include_router(r)
    app.include_router(api)

    @app.get("/health", include_in_schema=False)
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/health/ready", include_in_schema=False)
    def ready() -> JSONResponse:
        try:
            with SessionLocal() as db:
                db.execute(text("select 1 from alembic_version"))
            return JSONResponse({"status": "ready"})
        except Exception:
            log.exception("Readiness check failed")
            return JSONResponse({"status": "database unavailable"}, 503)

    if config.storage_backend == "local":
        public = Path(config.media_dir) / "public"
        public.mkdir(parents=True, exist_ok=True)
        app.mount("/media", StaticFiles(directory=public), name="media")
    return app


app = create_app()
