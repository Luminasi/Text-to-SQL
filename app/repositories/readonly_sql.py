"""只读 SQL 查询仓库。"""
import sqlite3
import sqlglot

from contextlib import closing
from typing import Any
from sqlglot import exp
from app.db import DB_FILE
from app.tools.error import ToolError

MAX_ROWS = 100

def run_sql_query(sql: str,max_rows: int = MAX_ROWS) -> tuple[list[str], list[dict[str, Any]]]:
    """执行只读 SELECT 查询，返回列名和行数据。"""

    expr = sqlglot.parse_one(sql, read="sqlite")
    if not isinstance(expr, exp.Query):
        raise ValueError(
            f"只允许执行只读 SELECT 查询，收到 {type(expr).__name__}"
        )

    db_uri = f"{DB_FILE.resolve().as_uri()}?mode=ro"
    with closing(sqlite3.connect(db_uri, uri=True)) as conn:
        conn.execute("PRAGMA query_only = ON;")
        conn.row_factory = sqlite3.Row
        cursor = conn.execute(sql)
        columns = [description[0] for description in cursor.description or []]
        rows = [dict(row) for row in cursor.fetchmany(max_rows)]

    return columns, rows
