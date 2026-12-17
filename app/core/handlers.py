"""Translate application and framework exceptions into public API errors."""

from collections.abc import Mapping
from uuid import UUID, uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from app.core.errors import (
    AppError,
    BusinessValidationError,
    ChatbotUnavailableError,
    ConflictError,
    ExternalServiceError,
    ExternalServiceTimeoutError,
    ForbiddenError,
    NotFoundError,
    UnauthorizedError,
)

_STATUS_BY_ERROR: dict[type[AppError], int] = {
    NotFoundError: 404,
    ConflictError: 409,
    BusinessValidationError: 422,
    UnauthorizedError: 401,
    ForbiddenError: 403,
    ExternalServiceError: 502,
    ChatbotUnavailableError: 503,
    ExternalServiceTimeoutError: 504,
}

_HTTP_ERRORS: dict[int, tuple[str, str]] = {
    400: ("BAD_REQUEST", "La requête est invalide."),
    401: ("AUTH_REQUIRED", UnauthorizedError.default_message),
    403: ("ROLE_FORBIDDEN", ForbiddenError.default_message),
    404: (NotFoundError.code, NotFoundError.default_message),
    405: ("METHOD_NOT_ALLOWED", "Cette méthode HTTP est interdite."),
    409: (ConflictError.code, ConflictError.default_message),
    422: ("VALIDATION_ERROR", "Les données de la requête sont invalides."),
    500: ("INTERNAL_ERROR", "Une erreur interne est survenue."),
    502: ("BAD_GATEWAY", ExternalServiceError.default_message),
    503: ("SERVICE_UNAVAILABLE", "Service temporairement indisponible."),
    504: ("GATEWAY_TIMEOUT", ExternalServiceTimeoutError.default_message),
}

_PUBLIC_HEADERS = {"allow", "retry-after", "www-authenticate"}


def _request_id(request: Request) -> str:
    value = getattr(request.state, "request_id", None)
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
    request.state.request_id = request_id
    return request_id


def _error_response(
    request: Request,
    status_code: int,
    code: str,
    message: str,
    headers: Mapping[str, str] | None = None,
) -> JSONResponse:
    request_id = _request_id(request)
    response_headers = {
        name.lower(): value
        for name, value in (headers or {}).items()
        if name.lower() in _PUBLIC_HEADERS and value.isprintable()
    }
    if status_code == 401:
        response_headers.setdefault("www-authenticate", "Bearer")
    response_headers["X-Request-ID"] = request_id

    return JSONResponse(
        status_code=status_code,
        content={"code": code, "message": message, "request_id": request_id},
        headers=response_headers,
    )


async def _handle_app_error(request: Request, exc: AppError) -> JSONResponse:
    # Resolve the most specific mapped ancestor, keeping the domain code.
    for error_type in type(exc).__mro__:
        if error_type in _STATUS_BY_ERROR:
            # Only published messages are safe to expose to clients.
            return _error_response(
                request,
                _STATUS_BY_ERROR[error_type],
                exc.code,
                exc.default_message,
            )
    return _error_response(request, 500, *_HTTP_ERRORS[500])


async def _handle_validation_error(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    return _error_response(request, 422, *_HTTP_ERRORS[422])


async def _handle_http_error(
    request: Request, exc: HTTPException
) -> JSONResponse:
    code, message = _HTTP_ERRORS.get(
        exc.status_code,
        (f"HTTP_{exc.status_code}", "La requête a échoué."),
    )
    return _error_response(
        request, exc.status_code, code, message, exc.headers
    )


async def _handle_unexpected_error(
    request: Request, exc: Exception
) -> JSONResponse:
    return _error_response(request, 500, *_HTTP_ERRORS[500])


def register_exception_handlers(app: FastAPI) -> None:
    app.add_exception_handler(AppError, _handle_app_error)
    app.add_exception_handler(RequestValidationError, _handle_validation_error)
    app.add_exception_handler(HTTPException, _handle_http_error)
    app.add_exception_handler(Exception, _handle_unexpected_error)
