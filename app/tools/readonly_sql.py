"""只读 SQL 查询工具。"""

import asyncio
import logging
import pprint
import sqlite3
import time
from typing import Any

import sqlglot
from pydantic import BaseModel, ConfigDict, Field
from sqlglot import exp

from app.repositories.readonly_sql import run_sql_query
from app.tools.error import ToolError
from app.tools.policy import ALLOWED_TABLES

SQL_TIMEOUT_SECONDS = 5.0
logger = logging.getLogger(__name__)


class ReadOnlySQLRequest(BaseModel):
    """只读 SQL 工具的输入结构。"""

    model_config = ConfigDict(extra="forbid")

    sql: str = Field(
        min_length=1,
        max_length=10_000,
        description="要执行的只读 SQL 语句",
    )


class QueryResult(BaseModel):
    """只读 SQL 工具的成功返回结构。"""

    model_config = ConfigDict(extra="forbid")

    columns: list[str] = Field(description="查询结果的列名")
    rows: list[dict[str, Any]] = Field(description="查询结果的数据行")
    row_count: int = Field(ge=0, description="查询结果的行数")


def _log_sql_tool_call(
    tables: list[str],
    status: str,
    start: float,
) -> None:
    """记录一次只读 SQL 工具调用。"""

    duration_ms = round((time.perf_counter() - start) * 1000, 1)
    logger.info(
        "tool_call",
        extra={
            "tool": "execute_readonly_sql",
            "table": ",".join(tables),
            "status": status,
            "duration_ms": duration_ms,
        },
    )


def extract_tables(expression: exp.Expression) -> list[str]:
    """提取 SQL 中真实使用的表名，去重并保持出现顺序。"""

    cte_names = {cte.alias for cte in getattr(expression, "ctes", [])}

    tables: list[str] = []
    seen: set[str] = set()

    for node in expression.find_all(exp.Table):
        name = node.name
        if name in cte_names or name in seen:
            continue
        seen.add(name)
        tables.append(name)

    return tables


async def execute_readonly_sql(
    request: ReadOnlySQLRequest,
) -> QueryResult | ToolError:
    """执行单条只读 SQL 查询。"""

    start = time.perf_counter()
    sql = request.sql.strip()
    tables: list[str] = []

    if not sql:
        _log_sql_tool_call(tables, "invalid_argument", start)
        return ToolError(
            code="INVALID_ARGUMENT",
            message="SQL 语句不能为空",
        )

    try:
        expressions = [e for e in sqlglot.parse(sql, read="sqlite") if e is not None]

        if len(expressions) == 0:
            _log_sql_tool_call(tables, "invalid_sql", start)
            return ToolError(code="INVALID_SQL", message="SQL 中未识别到有效语句")
        if len(expressions) > 1:
            _log_sql_tool_call(tables, "not_readonly", start)
            return ToolError(code="NOT_READONLY", message="禁止执行多条 SQL 语句")
        if not isinstance(expressions[0], exp.Query):
            _log_sql_tool_call(tables, "not_readonly", start)
            return ToolError(code="NOT_READONLY", message="只允许执行只读 SELECT 查询")

        tables = extract_tables(expressions[0])
    except (sqlglot.errors.ParseError, sqlglot.errors.TokenError):
        _log_sql_tool_call(tables, "invalid_sql", start)
        return ToolError(
            code="INVALID_SQL",
            message="SQL 语法无法解析",
        )

    if not tables:
        _log_sql_tool_call(tables, "invalid_sql", start)
        return ToolError(
            code="INVALID_SQL",
            message="SQL 中未识别到表",
        )

    invalid_tables = [
        table for table in tables if table.lower() not in ALLOWED_TABLES
    ]
    if invalid_tables:
        _log_sql_tool_call(tables, "table_not_found", start)
        return ToolError(
            code="TABLE_NOT_FOUND",
            message=f"不存在或不可访问的表：{invalid_tables}",
        )

    try:
        columns, rows = await asyncio.wait_for(
            asyncio.to_thread(run_sql_query, sql),
            timeout=SQL_TIMEOUT_SECONDS,
        )
    except asyncio.TimeoutError:
        _log_sql_tool_call(tables, "timeout", start)
        return ToolError(
            code="TOOL_TIMEOUT",
            message="执行 SQL 语句超时",
        )
    except ValueError as exc:
        _log_sql_tool_call(tables, "not_readonly", start)
        return ToolError(
            code="NOT_READONLY",
            message=str(exc),
        )
    except sqlite3.Error as exc:
        _log_sql_tool_call(tables, "sql_error", start)
        return ToolError(
            code="SQL_EXECUTION_ERROR",
            message=str(exc),
        )
    except Exception:
        _log_sql_tool_call(tables, "error", start)
        logger.exception(
            "execute_readonly_sql_error",
            extra={
                "tool": "execute_readonly_sql",
                "table": ",".join(tables),
            },
        )
        return ToolError(
            code="INTERNAL_ERROR",
            message="执行 SQL 语句时出错",
        )

    _log_sql_tool_call(tables, "success", start)
    return QueryResult(
        columns=columns,
        rows=rows,
        row_count=len(rows),
    )

if __name__ == "__main__":
    result = asyncio.run(execute_readonly_sql(ReadOnlySQLRequest(sql="SELECT * FROM customers")))
    pprint.pprint(result.model_dump())
