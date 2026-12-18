"""Application logging and HTTP request correlation."""

import logging
import time
from contextvars import ContextVar
from http import HTTPMethod
from logging.config import dictConfig
from uuid import UUID, uuid4

from starlette.datastructures import MutableHeaders, State
from starlette.requests import Request
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.config import LoggingSettings

# Share the ID with the exception handlers, including in sync endpoints.
_request_state: ContextVar[State | None] = ContextVar(
    "request_state", default=None
)


def get_request_id(state: State) -> str:
    value = getattr(state, "request_id", None)
    if isinstance(value, UUID):
        return str(value)
    if (
        isinstance(value, str)
        and 1 <= len(value) <= 80
        and value.isascii()
        and value.isprintable()
        and value == value.strip()
    ):
        return value

    request_id = str(uuid4())
    state.request_id = request_id
    return request_id


class _RequestFormatter(logging.Formatter):
    converter = staticmethod(time.gmtime)

    def format(self, record: logging.LogRecord) -> str:
        state = _request_state.get()
        record.request_id = get_request_id(state) if state else "-"
        # Objects and tracebacks can contain SQL parameters or user input.
        if not isinstance(record.msg, str):
            record.msg = type(record.msg).__name__
            record.args = ()
        record.exc_info = record.exc_text = record.stack_info = None
        return super().format(record)


def _keep_server_log(record: logging.LogRecord) -> bool:
    # Starlette re-raises handled failures to the ASGI server.
    return not (
        record.exc_info
        and str(record.msg).startswith("Exception in ASGI application")
    )


def configure_logging() -> None:
    level = LoggingSettings().log_level.strip().upper()
    if level not in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}:
        level = "INFO"

    dictConfig({
        "version": 1,
        "disable_existing_loggers": False,
        "formatters": {
            "application": {
                "()": _RequestFormatter,
                "format": (
                    "%(asctime)s | %(levelname)s | %(name)s | "
                    "request_id=%(request_id)s | %(message)s"
                ),
                "datefmt": "%Y-%m-%d %H:%M:%S",
            },
        },
        "handlers": {
            "stdout": {
                "class": "logging.StreamHandler",
                "stream": "ext://sys.stdout",
                "formatter": "application",
            },
        },
        "loggers": {
            "app": {
                "level": level,
                "handlers": ["stdout"],
                "propagate": False,
            },
            "uvicorn.access": {"handlers": [], "propagate": False},
            "uvicorn.error": {"filters": [_keep_server_log]},
        },
    })


def get_logger(name: str) -> logging.Logger:
    """Use fixed event messages without request data or exception text."""
    if name != "app" and not name.startswith("app."):
        name = f"app.{name}"
    return logging.getLogger(name)


_http_logger = get_logger("app.http")


def _log_request(
    request: Request,
    status: int,
    duration_ms: float,
    exception_type: str | None,
) -> None:
    method = request.method if request.method in HTTPMethod else "OTHER"
    route = getattr(request.scope.get("route"), "path", "<unmatched>")
    level = logging.INFO
    if exception_type or status >= 500:
        level = logging.ERROR
    elif status >= 400:
        level = logging.WARNING

    message = (
        f"method={method} route={route} "
        f"status={status} duration_ms={duration_ms:.2f}"
    )
    if exception_type:
        message += f" code=INTERNAL_ERROR exception={exception_type}"
    elif code := getattr(request.state, "error_code", None):
        message += f" code={code}"
    _http_logger.log(level, message)


class RequestLoggingMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(
        self, scope: Scope, receive: Receive, send: Send
    ) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request = Request(scope)
        get_request_id(request.state)
        token = _request_state.set(request.state)
        started = time.perf_counter()
        status = 500
        exception_type = None

        async def send_with_id(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                headers = MutableHeaders(scope=message)
                headers["X-Request-ID"] = get_request_id(request.state)
            await send(message)

        try:
            await self.app(scope, receive, send_with_id)
        except Exception as exc:
            # The outer server error handler builds the 500 response.
            exception_type = type(exc).__name__
            raise
        finally:
            try:
                duration_ms = (time.perf_counter() - started) * 1000
                _log_request(request, status, duration_ms, exception_type)
            finally:
                _request_state.reset(token)
