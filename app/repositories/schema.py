"""数据库表结构的读取仓库。"""

import sqlite3
from contextlib import closing

from app.db import DB_FILE


def _quote_identifier(identifier: str) -> str:
    """安全引用 SQLite 标识符。"""

    return '"' + identifier.replace('"', '""') + '"'

def read_table_schema(table: str) -> list[dict[str, str]]:
    """读取指定表的字段名称和字段类型。"""

    quoted_table = _quote_identifier(table)

    with closing(sqlite3.connect(DB_FILE)) as conn:
        rows = conn.execute(f"PRAGMA table_info({quoted_table})").fetchall()

    return [
        {
            "name": row[1],
            "type": row[2] or "UNKNOWN",
        }
        for row in rows
    ]
