"""Every failure leaves the service as an ``ErrorMessage``: a sentence for the user."""

import logging
import secrets

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from recitara.contract.errors import (
    BrokenProjectError,
    BugError,
    BusyError,
    ChangedMeanwhileError,
    ErrorMessage,
    InvalidChangeError,
    NotFoundError,
    NotReadyError,
    explain,
)
from recitara.ports import EngineUnavailableError, RecitaraError

log = logging.getLogger(__name__)

_STATUS: tuple[tuple[type[RecitaraError], int], ...] = (
    (NotFoundError, 404),
    (InvalidChangeError, 422),
    (ChangedMeanwhileError, 412),
    (BusyError, 409),
    (NotReadyError, 409),
    (EngineUnavailableError, 409),
    (BrokenProjectError, 409),
    (BugError, 500),
    (RecitaraError, 400),
)


def add_error_handlers(app: FastAPI) -> None:
    """Install the translation from exceptions to answers."""

    @app.exception_handler(RecitaraError)
    def explained(_: Request, error: RecitaraError) -> JSONResponse:
        return _answer(error)

    @app.exception_handler(RequestValidationError)
    def invalid(_: Request, error: RequestValidationError) -> JSONResponse:
        first = error.errors()[0]
        where = ".".join(str(part) for part in first["loc"][1:])
        told = f"{where}: {first['msg']}" if where else first["msg"]
        return _answer(InvalidChangeError(told))

    @app.exception_handler(HTTPException)
    def no_such_address(_: Request, error: HTTPException) -> JSONResponse:
        if error.status_code == 404:
            return _answer(NotFoundError("There is nothing at this address."))
        return _answer(RecitaraError(str(error.detail)), status=error.status_code)

    @app.exception_handler(Exception)
    def unexpected(request: Request, error: Exception) -> JSONResponse:
        if message := explain(error):
            return _answer(RecitaraError(message), status=500)
        reference = secrets.token_hex(4)
        log.error("%s %s failed (%s)", request.method, request.url.path, reference, exc_info=error)
        told = f"Something went wrong inside Recitara. The log has details under “{reference}”."
        return _answer(BugError(told))


def _answer(error: RecitaraError, *, status: int | None = None) -> JSONResponse:
    code = status or next(code for kind, code in _STATUS if isinstance(error, kind))
    return JSONResponse(ErrorMessage.of(error).model_dump(), status_code=code)
