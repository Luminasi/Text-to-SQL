from app.tools.readonly_sql import  ReadOnlySQLRequest,execute_readonly_sql
from app.tools.schema import get_schema
from openai import AsyncOpenAI
from app.core.config import settings
from app.tools.error import ToolError
from app.agent.policy import AGENT_SYSTEM_PROMPT,TOOL_ERROR_ACTIONS,get_tool_error_action,ToolErrorAction,MAX_RETRY_STEP,get_max_retry_step
from pydantic import ValidationError

import asyncio
import json
import logging

from app.core.logging import setup_logging

logger = logging.getLogger(__name__)

MAX_TOKEN_BUDGET = 12000
MAX_STEPS = 8
MAX_CONSECUTIVE_RETRIES = 1

client = AsyncOpenAI(
    api_key=settings.llm_api_key,
    base_url=settings.llm_base_url,
)

MODEL_NAME = settings.llm_model

TOOL_DEFINITIONS = [
    {
        "type": "function",
        "function": {
            "name": "get_schema",
            "description": "获取指定数据库表的字段结构信息。",
            "parameters": {
                "type": "object",
                "properties": {
                    "table": {
                        "type": "string",
                        "description": "要查看结构的表名。",
                    }
                },
                "required": ["table"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "execute_readonly_sql",
            "description": "执行一条只读 SELECT 查询并返回查询结果。",
            "parameters": {
                "type": "object",
                "properties": {
                    "sql": {
                        "type": "string",
                        "description": "要执行的只读 SQL 语句。",
                    }
                },
                "required": ["sql"],
                "additionalProperties": False,
            },
        },
    },
]

async def call_llm(messages:list):
    """调用LLM,根据当前消息序列，判断是否需要继续执行。"""
    logger.info("[call_llm] 发送 %d 条消息给 LLM", len(messages))

    return await client.chat.completions.create(
        model=MODEL_NAME,
        messages=messages,
        tools=TOOL_DEFINITIONS,
        tool_choice="auto",
    )

async def planner(messages: list) -> dict:
    """根据当前消息序列，判断是否需要继续执行。"""
    response = await call_llm(messages)
    message = response.choices[0].message
    raw_usage = getattr(response, "usage", None)
    usage = {
        "prompt_tokens": getattr(raw_usage, "prompt_tokens", 0) or 0,
        "completion_tokens": getattr(raw_usage, "completion_tokens", 0) or 0,
        "total_tokens": getattr(raw_usage, "total_tokens", 0) or 0,
    }
    if not message.tool_calls:
        logger.info("[planner] LLM 未申请调用工具 -> 走 final 分支")
        return {
            "type": "final",
            "answer": message.content or "",
            "usage": usage,
        }

    tool_calls = [
        {
            "id": tc.id,
            "type": tc.type,
            "function": {
                "name": tc.function.name,
                "arguments": tc.function.arguments,
            },
        }
        for tc in message.tool_calls
    ]

    logger.info("[planner] LLM 申请调用工具: %s", [tc.function.name for tc in message.tool_calls])

    return {
        "type": "tool_call",
        "usage": usage,
        "assistant_message": {
            "role": "assistant",
            "content": message.content,
            "tool_calls": tool_calls,
        },
    }

async def execute_tool(tool_name: str, arguments: dict):
    """执行工具调用。"""
    logger.info("[execute_tool] 执行工具: %s 参数: %s", tool_name, arguments)
    if tool_name == "get_schema":
        if "table" not in arguments:
            return ToolError(
                code="INVALID_ARGUMENT",
                message="工具参数必须包含 table 字段",
            )
        return await get_schema(arguments["table"])
    if tool_name == "execute_readonly_sql":
        try:
            request = ReadOnlySQLRequest(**arguments)
        except ValidationError:
            return ToolError(
                code="INVALID_ARGUMENT",
                message="工具参数必须包含 sql 字段，且 sql 字段必须是字符串类型",
            )
        else:
            return await execute_readonly_sql(request)
    else:
        return ToolError(
            code="UNKNOWN_TOOL",
            message=f"不支持的工具：{tool_name}",
        )


async def finalize_after_stop(
        messages: list,
        reason: str,
    ):
    """在最大步骤数后，返回最终答案。"""
    system_prompt = """你是任务收尾助手。
       请根据已有消息，说明已经完成了什么。
       说明当前卡在哪里。
       不要编造未验证的结果。
       """
    final_messages = [
        {
            "role": "system",
            "content": system_prompt,
        }
    ]
    # 使用 messages：把之前的完整对话历史放进收尾请求
    final_messages.extend(messages)
    # 使用 reason：告诉 LLM 为什么停止
    final_messages.append({
        "role": "user",
        "content": (
            f"本次任务停止原因是：{reason}。"
            "请根据当前执行情况，给出简洁、诚实、可操作的说明。"
        ),
    })

    try:
        response = await client.chat.completions.create(
            model=MODEL_NAME,
            messages=final_messages,
        )
        answer = response.choices[0].message.content
    except Exception:
        return (
            "任务在规定步骤内未完成，"
            "并且系统暂时无法生成详细说明，请稍后重试。"
        )
    return answer or "任务在规定步骤内未完成，请补充必要信息后重试。"

async def run_loop(query: str):
    messages = [
        {"role": "system", "content": AGENT_SYSTEM_PROMPT},
        {"role": "user", "content": query}
    ]
    steps = 0
    total_token = 0 # 总token数
    consecutive_retries = 0  # 当前已连续重试的次数（同错误码）
    last_error_code = None  # 上一次的错误码，用来判断"还是同一个错吗"
    last_failed_call = None
    try:
        while steps < MAX_STEPS:
            logger.info("===== 第 %d 轮循环 =====", steps + 1)
            logger.info("[run_loop] 当前 messages 有 %d 条", len(messages))
            #先执行planner来判断是否需要继续执行工具，通过tool_calls是否为空来判断
            decision = await planner(messages)
            total_token += decision["usage"]["total_tokens"]
            #若decision["type"]为final，则直接返回答案
            if decision["type"] == "final":
                logger.info("[run_loop] decision 类型 = final -> 跳出循环返回答案")
                logger.info("[run_loop] 总token数: %d", total_token)
                #Planner里面已经调用了call_llm，并把答案存储到了decision["answer"]中，所以这里直接返回答案
                return decision["answer"]

            if total_token >= MAX_TOKEN_BUDGET:
                logger.warning("[run_loop] Token 预算已耗尽 (%d/%d)", total_token, MAX_TOKEN_BUDGET)
                return await finalize_after_stop(
                    messages,
                    reason=f"Token 预算已耗尽 ({total_token}/{MAX_TOKEN_BUDGET})",
                )

            logger.info("[run_loop] decision 类型 = tool_call，提取 assistant_message 并执行工具")
            #从decision中提取assistant_message，做好append的准备，因为loop没有结束，我们需要给下一轮loop的LLM推理使用
            #从assistant_message中提取tool_call
            assistant_message = decision["assistant_message"]
            messages.append(assistant_message)

            stop_reason = None

            for tool_call in assistant_message["tool_calls"]:
                #从tool_call中提取tool_name、arguments、tool_call_id，准备执行工具，并准备append工具结果
                tool_name = tool_call["function"]["name"]
                tool_call_id = tool_call["id"]
                tool_result = None
                try:
                    arguments = json.loads(tool_call["function"]["arguments"])
                    if not isinstance(arguments, dict):
                        tool_result = ToolError(
                            code="INVALID_ARGUMENT",
                            message="工具参数必须是 JSON 对象",
                        )
                except json.JSONDecodeError:
                    tool_result = ToolError(
                        code="INVALID_ARGUMENT",
                        message="工具参数不是合法的 JSON 格式",
                    )
                    # 抓获异常，若参数不是JSON格式，则返回ToolError
                if tool_result is None:
                    tool_result = await execute_tool(tool_name, arguments)
                content = tool_result.model_dump() if hasattr(tool_result,"model_dump") else tool_result  # ④ 转换在 append 前
                if not isinstance(content, str):
                    content = json.dumps(content, ensure_ascii=False)
                messages.append({"role": "tool", "tool_call_id": tool_call_id, "content": content})
                # 错误判断放在这里，且在此条 tool 消息之后
                if isinstance(tool_result, ToolError):
                    action = get_tool_error_action(tool_result.code)
                    if action is ToolErrorAction.TERMINATE:
                        stop_reason = f"{tool_result.code}: {tool_result.message}"

                    elif action is ToolErrorAction.RETRY:
                        failed_call = (
                            tool_name,
                            tool_call["function"]["arguments"],
                            tool_result.code,
                        )
                        if (
                            tool_result.code in {"INVALID_SQL", "SQL_EXECUTION_ERROR", "INVALID_ARGUMENT"}
                            and failed_call == last_failed_call
                        ):
                            if stop_reason is None:
                                stop_reason = f"模型重复了完全相同的无效调用: {tool_result.code}: {tool_result.message}"
                        last_failed_call = failed_call

                        if tool_result.code == last_error_code:
                            consecutive_retries += 1
                        else:
                            consecutive_retries = 1
                            last_error_code = tool_result.code
                        if consecutive_retries > get_max_retry_step(tool_result.code):
                            if stop_reason is None:
                                stop_reason = f"同一错误反复发生已超过重试上限: {tool_result.code}: {tool_result.message}"
                else:
                    consecutive_retries = 0  # 当前已连续重试的次数（同错误码）
                    last_error_code = None  # 上一次的错误码，用来判断"还是同一个错吗"
                    last_failed_call = None
            if stop_reason is not None:
                logger.info("[run_loop] 提前终止: %s, 总token数: %d", stop_reason, total_token)
                return await finalize_after_stop(messages, reason=stop_reason)
            logger.info("[run_loop] -> 已把 assistant_message 与 tool 结果追加进 messages，现在共 %d 条", len(messages))
            #若tool_result是QueryResult类型，则需要转换为字典

            steps += 1
            #若tool_result是ToolError类型，则根据错误码判断是否终止循环
        logger.info("[run_loop] 达到最大步数 (%d), 总token数: %d", MAX_STEPS, total_token)
        return await finalize_after_stop(messages, reason="最大步骤数超过")
    except Exception as exc:
        reason = f"循环内部异常: {type(exc).__name__}: {exc}"
        logger.exception("[run_loop] 循环内部异常, 总token数: %d", total_token)
        return await finalize_after_stop(messages, reason=reason)


if __name__ == "__main__":
    async def main():
        setup_logging(settings.log_level)
        queries = [
            "你是谁，介绍一下你自己",
            "请查询每个城市的客户数量",
            "查询一下opop这张表里面有几个属性",
        ]
        for q in queries:
            print(await run_loop(q))
        await client.close()   # 事件循环销毁前，优雅关闭 httpx 连接池

    asyncio.run(main())