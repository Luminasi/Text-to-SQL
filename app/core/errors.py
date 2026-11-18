from fastapi.responses import JSONResponse
import logging

from starlette.exceptions import HTTPException as StarletteHTTPException
from fastapi.exceptions import RequestValidationError

from app.core.exceptions import AppError

logger = logging.getLogger(__name__)


def error_response(request, code: str, message: str, status_code: int) -> JSONResponse:
    request_id = getattr(request.state, "request_id", "") or ""
    return JSONResponse(
        status_code=status_code,
        content={"error": {"code": code, "message": message, "request_id": request_id}},
        headers={"X-Request-ID": request_id},  # 取不到就空串兜底
    )

# 1. AppError：直接用异常自带的字段
async def app_error_handler(request, exc: AppError) -> JSONResponse:
    return error_response(request, exc.code, exc.message, exc.status_code)


# 2. RequestValidationError：FastAPI 参数校验失败
async def validation_error_handler(request, exc: RequestValidationError) -> JSONResponse:
    msg = exc.errors()[0]["msg"] if exc.errors() else "参数校验失败"
    return error_response(request, "VALIDATION_ERROR", msg, 422)


# 3. StarletteHTTPException：404 / 405 这类
def _status_to_code(status: int) -> str:
    return {404: "NOT_FOUND", 405: "METHOD_NOT_ALLOWED"}.get(status, "HTTP_ERROR")


async def http_error_handler(request, exc: StarletteHTTPException) -> JSONResponse:
    code = _status_to_code(exc.status_code)
    return error_response(request, code, str(exc.detail), exc.status_code)


# 4. Exception：兜底，必须打完整日志
async def unhandled_error_handler(request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled exception: %s", exc)  # 完整堆栈
    return error_response(request, "INTERNAL_ERROR", "内部服务器错误", 500)