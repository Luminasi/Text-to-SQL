import time
from fastapi import APIRouter
from app.schemas.query import QueryRequest, QueryResponse
from app.services.text2sql import run_text2sql

router = APIRouter()


@router.post("/queries", response_model=QueryResponse)
async def queries(query: QueryRequest):
    start_time = time.perf_counter()
    answer = await run_text2sql(query.question)
    elapsed_ms = round((time.perf_counter() - start_time) * 1000, 2)
    return QueryResponse(answer=answer, elapsed_ms=elapsed_ms)
