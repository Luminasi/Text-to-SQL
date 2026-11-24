from app.tools.readonly_sql import  ReadOnlySQLRequest,execute_readonly_sql
from app.tools.schema import get_schema
from openai import AsyncOpenAI
from app.core.config import settings
from app.tools.error import ToolError
from app.agent.policy import AGENT_SYSTEM_PROMPT,TOOL_ERROR_ACTIONS,get_tool_error_action,ToolErrorAction,MAX_RETRY_STEP,get_max_retry_step

import asyncio
import json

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
    print(f"[call_llm] 发送 {len(messages)} 条消息给 LLM")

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

    if not message.tool_calls:
        print(f"[planner] LLM 未申请调用工具 -> 走 final 分支")
        return {
            "type": "final",
            "answer": message.content or "",
        }

    tool_call = message.tool_calls[0]
    print(f"[planner] LLM 申请调用工具: {tool_call.function.name} 参数: {tool_call.function.arguments}")

    return {
        "type": "tool_call",
        "tool_name": tool_call.function.name,
        "arguments": json.loads(tool_call.function.arguments),
        "tool_call_id": tool_call.id,

        "assistant_message": {
            "role": "assistant",
            "content": message.content,
            "tool_calls": [
                {
                    "id": tool_call.id,
                    "type": tool_call.type,
                    "function": {
                        "name": tool_call.function.name,
                        "arguments": tool_call.function.arguments,
                    },
                }
            ],
        },
    }

async def execute_tool(tool_name: str, arguments: dict):
    print(f"[execute_tool] 执行工具: {tool_name} 参数: {arguments}")
    if tool_name == "get_schema":
        return await get_schema(arguments["table"])
    if tool_name == "execute_readonly_sql":
        request = ReadOnlySQLRequest(
            sql=arguments["sql"]
        )
        return await execute_readonly_sql(request)
    else:
        return ToolError(
            code="UNKNOWN_TOOL",
            message=f"不支持的工具：{tool_name}",
        )

    """执行工具调用。"""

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
    consecutive_retries = 0  # 当前已连续重试的次数（同错误码）
    last_error_code = None  # 上一次的错误码，用来判断"还是同一个错吗"
    try:
        while steps < MAX_STEPS:
            print(f"\n===== 第 {steps + 1} 轮循环 =====")
            print(f"[run_loop] 当前 messages 有 {len(messages)} 条")
            #先执行planner来判断是否需要继续执行工具，通过tool_calls是否为空来判断
            decision = await planner(messages)
            #若decision["type"]为final，则直接返回答案
            if decision["type"] == "final":
                print(f"[run_loop] decision 类型 = final -> 跳出循环返回答案")
                #Planner里面已经调用了call_llm，并把答案存储到了decision["answer"]中，所以这里直接返回答案
                return decision["answer"]

            print(f"[run_loop] decision 类型 = tool_call，提取 assistant_message 并执行工具")
            #从decision中提取assistant_message，做好append的准备，因为loop没有结束，我们需要给下一轮loop的LLM推理使用
            #从assistant_message中提取tool_call
            assistant_message = decision["assistant_message"]
            tool_call = assistant_message["tool_calls"][0]
            #从tool_call中提取tool_name、arguments、tool_call_id，准备执行工具，并准备append工具结果
            tool_name = tool_call["function"]["name"]
            arguments = json.loads(tool_call["function"]["arguments"])
            tool_call_id = tool_call["id"]


            tool_result = await execute_tool(
                tool_name,
                arguments,
            )

            messages.append(assistant_message)
            print(f"[run_loop] ↳ 已把 assistant_message 追加进 messages，现在共 {len(messages)} 条")
            #若tool_result是QueryResult类型，则需要转换为字典
            if hasattr(tool_result, "model_dump"):
                content = tool_result.model_dump()
            else:
                content = tool_result

            if not isinstance(content, str):
                content = json.dumps(content, ensure_ascii=False)
            #把工具结果追加进messages
            messages.append({
                "role": "tool",
                "tool_call_id": tool_call_id,
                "content": content,
            })
            print(f"[run_loop] ↳ 已把 tool 结果追加进 messages，现在共 {len(messages)} 条")
            #增加步骤数，上限为10次
            steps += 1
            #若tool_result是ToolError类型，则根据错误码判断是否终止循环
            if isinstance(tool_result, ToolError):
                #根据错误码找对应的ToolErrorAction，判断是否终止循环
                action = get_tool_error_action(tool_result.code)
                #若action是TERMINATE，则返回最终答案,不管其他的错误是因为Retry是重新尝试再走一遍loop，符合代码本身的逻辑，不用加以干涉
                if action is ToolErrorAction.TERMINATE:
                    #调用finalize_after_stop用LLM再次读取报错信息，返回可能出错的地方和解决方法
                    return await finalize_after_stop(
                        messages,
                        reason=f"{tool_result.code}: {tool_result.message}",
                    )
                elif action is ToolErrorAction.RETRY:
                    if tool_result.code == last_error_code:
                        consecutive_retries += 1
                    else:
                        consecutive_retries = 1
                        last_error_code = tool_result.code
                    if consecutive_retries > get_max_retry_step(tool_result.code):
                        return await finalize_after_stop(
                            messages,
                            reason=f"同一错误反复发生已超过重试上限: {tool_result.code}: {tool_result.message}",
                        )
        return await finalize_after_stop(messages, reason="最大步骤数超过")
    except Exception as exc:
        reason = f"循环内部异常: {type(exc).__name__}: {exc}"
        return await finalize_after_stop(messages, reason=reason)


if __name__ == "__main__":
    async def main():
        queries = [
            "你是谁，介绍一下你自己",
            "请查询每个城市的客户数量",
            "查询一下opop这张表里面有几个属性",
        ]
        for q in queries:
            print(await run_loop(q))
        await client.close()   # 事件循环销毁前，优雅关闭 httpx 连接池

    asyncio.run(main())