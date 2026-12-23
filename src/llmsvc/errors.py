import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from llmkit import ProviderError, request_id
from starlette.exceptions import HTTPException as StarletteHTTPException

from .schemas import ErrorBody, ErrorDetail

log = logging.getLogger(__name__)

_CODES = {
    400: "bad_request",
    401: "unauthorized",
    403: "forbidden",
    404: "not_found",
    409: "conflict",
    422: "validation_error",
    429: "rate_limited",
}


def error_body(code: str, message: str) -> ErrorBody:
    return ErrorBody(error=ErrorDetail(code=code, message=message, request_id=request_id.get()))


def error_response(status: int, code: str, message: str) -> JSONResponse:
    body = error_body(code, message)
    return JSONResponse(
        status_code=status, content=body.model_dump(), headers={"X-Request-ID": request_id.get()}
    )


async def handle_validation(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, RequestValidationError)
    first = exc.errors()[0]
    field = ".".join(str(p) for p in first["loc"] if p != "body")
    message = f"{field}: {first['msg']}" if field else first["msg"]
    return error_response(422, "validation_error", message)


async def handle_http(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, StarletteHTTPException)
    code = _CODES.get(exc.status_code, "http_error")
    return error_response(exc.status_code, code, str(exc.detail))


def map_provider_error(exc: ProviderError) -> tuple[int, str, str]:
    """Return our status, code and message. The provider's own body only goes to the log."""
    log.warning(
        "provider error",
        extra={
            "ctx": {
                "error": str(exc),
                "provider_status": exc.status_code,
                "provider_body": exc.body,
            }
        },
    )
    if exc.status_code == 429:
        return 429, "rate_limited", "The model provider is rate limiting requests."
    if exc.status_code in (400, 404, 422):
        return 400, "provider_rejected", "The model provider rejected the request."
    # Includes 401 and 403: those are about our API key, not the caller.
    return 502, "provider_error", "The model provider failed."


async def handle_provider(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, ProviderError)
    return error_response(*map_provider_error(exc))


def stream_error(exc: Exception) -> ErrorBody:
    """The error for a stream that already sent its 200 status."""
    if isinstance(exc, ProviderError):
        _, code, message = map_provider_error(exc)
        return error_body(code, message)
    log.error("unhandled error in stream", exc_info=exc)
    return error_body("internal_error", "An internal error occurred.")


async def handle_unexpected(request: Request, exc: Exception) -> JSONResponse:
    log.exception("unhandled error", extra={"ctx": {"path": request.url.path}})
    return error_response(500, "internal_error", "An internal error occurred.")


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(RequestValidationError, handle_validation)
    app.add_exception_handler(StarletteHTTPException, handle_http)
    app.add_exception_handler(ProviderError, handle_provider)
    app.add_exception_handler(Exception, handle_unexpected)
