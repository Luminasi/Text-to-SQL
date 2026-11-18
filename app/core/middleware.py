import logging
import time
import uuid

from app.core.logging import request_id_var

logger = logging.getLogger(__name__)


def _log_request(request, *, status: int, start: float):
    duration_ms = round((time.perf_counter() - start) * 1000, 1)
    logger.info(
        "request",
        extra={
            "method": request.method,
            "path": request.url.path,
            "status": status,
            "duration_ms": duration_ms,
        },
    )


async def request_id_middleware(request, call_next):
    request_id = uuid.uuid4().hex[:12]
    request.state.request_id = request_id
    request_id_var.set(request_id)

    start = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        # 异常路径：没有 response 可读，记 500 再原样抛出去，
        # 让错误处理链（errors.py）继续接管
        _log_request(request, status=500, start=start)
        raise

    _log_request(request, status=response.status_code, start=start)
    response.headers["X-Request-ID"] = request_id
    return response