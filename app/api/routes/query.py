import time
from fastapi import APIRouter
from app.schemas.query import QueryRequest, QueryResponse
from app.services.text2sql import generate_sql

router = APIRouter()

# 装饰器写 @router.post("/queries", response_model=QueryResponse)
# async def，参数签名 request: QueryRequest
# 函数体第一步：t0 = time.perf_counter()
# 调 generate_sql(request.question, request.max_rows)，把返回的字符串存进一个变量

@router.post("/queries", response_model=QueryResponse)
async def queries(query: QueryRequest):
    start_time = time.perf_counter()
    sql = generate_sql(query.question, query.max_rows)
    end_time = time.perf_counter()
    elapsed_ms = (end_time - start_time) * 1000
    return QueryResponse(sql=sql, row_count=0, elapsed_ms=elapsed_ms)
