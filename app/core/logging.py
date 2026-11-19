import contextvars

import json
import logging
import time

request_id_var = contextvars.ContextVar("request_id", default="")

# 可以从 extra 带进日志的自定义字段白名单
EXTRA_FIELDS = ("method", "path", "status", "duration_ms", "tool", "table")

class JsonFormatter(logging.Formatter):
    def format(self, record):
        data = {
            "ts": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(record.created)),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
            "request_id": request_id_var.get(""),
        }
        # 白名单：extra 传进来的字段，有就塞进日志，没有就跳过
        for field in EXTRA_FIELDS:
            value = record.__dict__.get(field)
            if value is not None:
                data[field] = value
        return json.dumps(data, ensure_ascii=False)

def setup_logging(level="INFO"):
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    logging.basicConfig(level=level, force=True, handlers=[handler])

    # uvicorn 自己有三个 logger，全接管过来，都用我们的 JSON 格式
    for name in ("uvicorn", "uvicorn.error", "uvicorn.access"):
        logger = logging.getLogger(name)
        logger.handlers.clear()          # 拆掉它默认的文本保安
        logger.setLevel(level)
        logger.addHandler(handler)       # 换上我们的 JSON 保安
        logger.propagate = False         # 关掉冒泡，避免日志打两遍