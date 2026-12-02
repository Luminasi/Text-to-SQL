"""Text-to-SQL 服务层，衔接 API 路由与 Agent Loop。"""

from app.agent.loop import run_loop


async def run_text2sql(question: str) -> str:
    """调用 Agent Loop 回答用户的自然语言数据查询。"""

    return await run_loop(question)
