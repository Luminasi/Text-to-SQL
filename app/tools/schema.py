"""数据库结构查看工具。"""
import pprint
import asyncio
import logging
import time
from pydantic import BaseModel, ConfigDict, Field

from app.repositories.schema import read_table_schema
from app.tools.error import ToolError

TOOL_TIMEOUT_SECONDS = 3.0
logger = logging.getLogger(__name__)

ALLOWED_TABLES = {
    "customers",
    "products",
    "orders",
    "order_items",
}


def _log_tool_call(table: object, status: str, start: float) -> None:
    """记录一次 get_schema 工具调用。"""

    duration_ms = round((time.perf_counter() - start) * 1000, 1)
    logger.info(
        "tool_call",
        extra={
            "tool": "get_schema",
            "table": str(table),
            "status": status,
            "duration_ms": duration_ms,
        },
    )


class SchemaColumn(BaseModel):
    """提供给 Text-to-SQL Agent 的单个字段。"""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, description="字段名称")
    type: str = Field(min_length=1, description="字段的数据类型")


class TableSchema(BaseModel):
    """``get_schema`` 返回的结构化表信息。"""

    model_config = ConfigDict(extra="forbid")

    table: str = Field(min_length=1, description="表名称")
    columns: list[SchemaColumn] = Field(min_length=1, description="表中的字段列表")


async def get_schema(table: str) -> TableSchema | ToolError:
    """从当前 SQLite 数据库获取指定表的结构信息。"""

    start = time.perf_counter()

    if not isinstance(table, str):
        _log_tool_call(table, "invalid_argument", start)
        return ToolError(
            code="INVALID_ARGUMENT",
            message="表名必须是字符串",
        )

    table = table.strip().lower()

    if not table:
        _log_tool_call(table, "invalid_argument", start)
        return ToolError(
            code="INVALID_ARGUMENT",
            message="表名不能为空",
        )

    if table not in ALLOWED_TABLES:
        _log_tool_call(table, "table_not_found", start)
        return ToolError(
            code="TABLE_NOT_FOUND",
            message="指定的表不存在或不可访问",
        )

    try:
        columns = await asyncio.wait_for(
            asyncio.to_thread(read_table_schema, table),
            timeout=TOOL_TIMEOUT_SECONDS,
        )

    except asyncio.TimeoutError:
        _log_tool_call(table, "timeout", start)
        return ToolError(
            code="TOOL_TIMEOUT",
            message="获取表结构超时",
        )

    except Exception:
        _log_tool_call(table, "error", start)
        logger.exception(
            "get_schema_error",
            extra={
                "tool": "get_schema",
                "table": table,
            },
        )
        return ToolError(
            code="INTERNAL_ERROR",
            message="获取表结构时出错",
        )

    if not columns:
        _log_tool_call(table, "table_not_found", start)
        return ToolError(
            code="TABLE_NOT_FOUND",
            message="指定的表不存在或没有字段",
        )

    _log_tool_call(table, "success", start)
    return TableSchema(table=table, columns=columns)

if __name__ == "__main__":
    result = asyncio.run(get_schema("customers"))
    pprint.pprint(result.model_dump())

