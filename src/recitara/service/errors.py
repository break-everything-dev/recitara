"""Every failure leaves the server as ``{"detail": "a sentence for the user"}``."""

import logging
import secrets

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from recitara.domain.base import Model
from recitara.ports import EngineUnavailableError, RecitaraError
from recitara.project.errors import (
    BrokenProjectError,
    BusyError,
    ChangedMeanwhileError,
    InvalidChangeError,
    NotFoundError,
    NotReadyError,
    explain,
)

log = logging.getLogger(__name__)

_STATUS: tuple[tuple[type[RecitaraError], int], ...] = (
    (NotFoundError, 404),
    (InvalidChangeError, 422),
    (ChangedMeanwhileError, 412),
    (BusyError, 409),
    (NotReadyError, 409),
    (EngineUnavailableError, 409),
    (BrokenProjectError, 409),
    (RecitaraError, 400),
)


class ErrorMessage(Model):
    """What went wrong and, where possible, what to do."""

    detail: str


def add_error_handlers(app: FastAPI) -> None:
    """Install the translation from exceptions to answers."""

    @app.exception_handler(RecitaraError)
    def explained(_: Request, error: RecitaraError) -> JSONResponse:
        status = next(code for kind, code in _STATUS if isinstance(error, kind))
        return _answer(status, str(error))

    @app.exception_handler(RequestValidationError)
    def invalid(_: Request, error: RequestValidationError) -> JSONResponse:
        first = error.errors()[0]
        where = ".".join(str(part) for part in first["loc"][1:])
        return _answer(422, f"{where}: {first['msg']}" if where else first["msg"])

    @app.exception_handler(Exception)
    def unexpected(request: Request, error: Exception) -> JSONResponse:
        if message := explain(error):
            return _answer(500, message)
        reference = secrets.token_hex(4)
        log.error("%s %s failed (%s)", request.method, request.url.path, reference, exc_info=error)
        return _answer(
            500, f"Something went wrong inside Recitara. The log has details under “{reference}”."
        )


def _answer(status: int, detail: str) -> JSONResponse:
    return JSONResponse({"detail": detail}, status_code=status)
