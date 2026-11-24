"""只读 SQL 查询仓库。"""

import sqlite3
from contextlib import closing
from typing import Any

import sqlglot
from sqlglot import exp

from app.db import DB_FILE


def run_sql_query(sql: str) -> tuple[list[str], list[dict[str, Any]]]:
    """执行只读 SELECT 查询，返回列名和行数据。"""

    expr = sqlglot.parse_one(sql, read="sqlite")
    if not isinstance(expr, exp.Query):
        raise ValueError(
            f"只允许执行只读 SELECT 查询，收到 {type(expr).__name__}"
        )

    with closing(sqlite3.connect(DB_FILE)) as conn:
        conn.row_factory = sqlite3.Row
        cursor = conn.execute(sql)
        columns = [description[0] for description in cursor.description or []]
        rows = [dict(row) for row in cursor.fetchall()]

    return columns, rows
