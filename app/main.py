from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException
from app.api.routes import query
from app.api.routes import health
from app.api.routes import customers
from app.api.routes import memory
from app.core.middleware import request_id_middleware
from app.core.exceptions import AppError
from app.core.errors import (
    app_error_handler,
    validation_error_handler,
    http_error_handler,
    unhandled_error_handler,
)
from app.core.config import settings
from app.core.logging import setup_logging

setup_logging(settings.log_level)

app = FastAPI(title="Text-to-SQL")
app.include_router(query.router)
app.include_router(health.router)
app.include_router(customers.router)
app.include_router(memory.router)
app.middleware("http")(request_id_middleware)

app.add_exception_handler(AppError, app_error_handler)
app.add_exception_handler(RequestValidationError, validation_error_handler)
app.add_exception_handler(StarletteHTTPException, http_error_handler)
app.add_exception_handler(Exception, unhandled_error_handler)