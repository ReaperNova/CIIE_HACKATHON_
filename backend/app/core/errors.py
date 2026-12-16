"""One error shape for the whole API: {"error": {"code", "message", "fields"}}."""

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException


class AppError(Exception):
    status_code = status.HTTP_400_BAD_REQUEST
    code = "bad_request"

    def __init__(self, message: str, code: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.code = code or self.code


class UnauthorizedError(AppError):
    status_code = status.HTTP_401_UNAUTHORIZED
    code = "unauthorized"


class ForbiddenError(AppError):
    status_code = status.HTTP_403_FORBIDDEN
    code = "forbidden"


class NotFoundError(AppError):
    status_code = status.HTTP_404_NOT_FOUND
    code = "not_found"


class ConflictError(AppError):
    status_code = status.HTTP_409_CONFLICT
    code = "conflict"


def _body(code: str, message: str, fields: dict[str, str] | None = None) -> dict:
    return {"error": {"code": code, "message": message, "fields": fields or {}}}


def _handle_app_error(_: Request, error: AppError) -> JSONResponse:
    headers = {"WWW-Authenticate": "Bearer"} if error.status_code == 401 else None
    return JSONResponse(_body(error.code, error.message), error.status_code, headers)


def _handle_http_exception(_: Request, error: HTTPException) -> JSONResponse:
    return JSONResponse(_body("http_error", str(error.detail)), error.status_code, error.headers)


def _handle_validation_error(_: Request, error: RequestValidationError) -> JSONResponse:
    # Never echo the submitted value back: it may be a password.
    fields = {
        str(item["loc"][-1]): item["msg"].removeprefix("Value error, ") for item in error.errors()
    }
    return JSONResponse(
        _body("validation_error", "Please check the highlighted details.", fields), 422
    )


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(AppError, _handle_app_error)
    app.add_exception_handler(HTTPException, _handle_http_exception)
    app.add_exception_handler(RequestValidationError, _handle_validation_error)
