# 定义 QueryRequest：
#
# question: str，3–200 字，写 description
# max_rows: int，默认 50，范围 1–500，写 description
# 定义 QueryResponse：
#
# sql: str
# row_count: int
# elapsed_ms: float
# 写 POST /queries，用 response_model=QueryResponse，先返回假数据
#
# 起服务，发三次请求：
from pydantic import BaseModel, Field

class QueryRequest(BaseModel):
    question: str = Field(min_length=3, max_length=200, description="用户的自然语言问题")
    max_rows: int = Field(default=50, ge=1, le=500, description="返回的行数，默认 50，范围 1–500")


class QueryResponse(BaseModel):
    answer: str = Field(description="Agent 给出的最终回答")
    sql: str | None = Field(default=None, description="生成的 SQL 语句（如有）")
    row_count: int = Field(default=0, description="返回的行数")
    elapsed_ms: float = Field(description="查询耗时（毫秒）")

