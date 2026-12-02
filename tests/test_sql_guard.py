"""SQL Guard 与只读查询工具的守卫测试。"""

import asyncio
import sqlite3

import pytest

from app.repositories.readonly_sql import run_sql_query
from app.tools.error import ToolError
from app.tools.readonly_sql import QueryResult, ReadOnlySQLRequest, execute_readonly_sql


def test_valid_select_with_trailing_semicolon():
    """末尾带分号的合法只读 SELECT 应正常放行。"""
    result = asyncio.run(
        execute_readonly_sql(
            ReadOnlySQLRequest(sql="SELECT COUNT(*) AS cnt FROM customers;")
        )
    )
    assert isinstance(result, QueryResult)
    assert result.row_count == 1
    assert result.rows[0]["cnt"] == 20


@pytest.mark.parametrize(
    "bad_sql",
    [
        "SELECT * FROM customers; DROP TABLE customers;",
        "DELETE FROM customers;",
        "UPDATE customers SET city = '北京';",
        "INSERT INTO customers (name) VALUES ('hack');",
    ],
)
def test_non_readonly_and_multi_statement_blocked(bad_sql: str):
    """多语句拼接与写操作必须返回 NOT_READONLY（触发终止而非重试）。"""
    result = asyncio.run(execute_readonly_sql(ReadOnlySQLRequest(sql=bad_sql)))
    assert isinstance(result, ToolError)
    assert result.code == "NOT_READONLY"


def test_disallowed_table_blocked():
    """白名单之外的表必须返回 TABLE_NOT_FOUND。"""
    result = asyncio.run(
        execute_readonly_sql(ReadOnlySQLRequest(sql="SELECT * FROM users;"))
    )
    assert isinstance(result, ToolError)
    assert result.code == "TABLE_NOT_FOUND"


def test_run_sql_query_respects_max_rows():
    """仓库层 fetchmany(max_rows) 必须限制最大返回行数。"""
    columns, rows = run_sql_query("SELECT * FROM customers", max_rows=3)
    assert "customer_id" in columns
    assert len(rows) == 3


def test_run_sql_query_rejects_write_at_engine_level():
    """即使绕过工具层直接传 PRAGMA 写入语句，也会被拦截。"""
    with pytest.raises((ValueError, sqlite3.Error)):
        run_sql_query("DELETE FROM customers WHERE customer_id = 1")
