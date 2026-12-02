import operator
import logging
import json
# graph.py 顶部
from typing import Annotated,TypedDict
from app.agent.loop import call_llm, execute_tool, client, MODEL_NAME
from app.agent.loop import AGENT_SYSTEM_PROMPT, TOOL_DEFINITIONS, MAX_TOKEN_BUDGET, MAX_STEPS

from app.agent.policy import get_tool_error_action, ToolErrorAction, get_max_retry_step
from app.tools.error import ToolError
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import MemorySaver

logger = logging.getLogger(__name__)
checkpointer = MemorySaver()

class AgentState(TypedDict, total=False):
    messages: Annotated[list[dict], operator.add]
    steps: int
    total_token: int
    consecutive_retries: int
    last_error_code: str | None
    last_failed_call: tuple[str, str, str] | None
    stop_reason: str | None
    answer: str | None

async def planner_node(state: AgentState) -> dict:
    messages = state["messages"]

    # 调 LLM —— 注意只传一个参数
    response = await call_llm(messages)
    message = response.choices[0].message
    usage = getattr(response, "usage", None)
    new_total = state.get("total_token", 0) + (getattr(usage, "total_tokens", 0) or 0)

    if not message.tool_calls:
        # LLM 直接给答案 → 写 answer，条件边看到有值就结束
        return {
            "messages": [],                           # 没有新增消息，空增量合法
            "total_token": new_total,
            "answer": message.content or "",
        }
    if new_total >= MAX_TOKEN_BUDGET:
        return {
            "total_token": new_total,
            "stop_reason": f"Token 预算已耗尽 ({new_total}/{MAX_TOKEN_BUDGET})",
        }
    # LLM 要调工具 → 追加 assistant 消息 + 步数+1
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
    assistant_msg = {
        "role": "assistant",
        "content": message.content or "",
        "tool_calls": tool_calls,
    }
    return {
        "messages": [assistant_msg],      # ← 只返回增量
        "total_token": new_total,
        "steps": state.get("steps", 0) + 1,
    }

async def finalize_node(state: AgentState) -> dict:
    system_prompt = """你是任务收尾助手。
       请根据已有消息，说明已经完成了什么。
       说明当前卡在哪里。
       不要编造未验证的结果。
       """
    final_messages = [
        {"role": "system", "content": system_prompt},
    ]
    reason = state.get("stop_reason") or "达到最大步数"
    final_messages.extend(state["messages"])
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
        return {"answer": "任务未完成，且暂时无法生成说明，请稍后重试。"}
    return {"answer": answer or "任务未完成，请补充必要信息后重试。"}
async def tools_node(state: AgentState) -> dict:
    # 1. 从 state 读出需要的旧状态
    consecutive_retries = state.get("consecutive_retries", 0)
    last_error_code = state.get("last_error_code", None)
    last_failed_call = state.get("last_failed_call", None)
    # 2. 取本轮 assistant 消息（planner_node 刚追加的最后一条）
    assistant_message = state["messages"][-1]

    stop_reason = None
    new_messages = []  # ← 只收集本轮 tool 结果，不是 state["messages"]
    for tool_call in assistant_message["tool_calls"]:
        tool_name = tool_call["function"]["name"]
        tool_call_id = tool_call["id"]
        tool_result = None
        # --- json 参数解析（照搬 loop.py）---
        try:
            arguments = json.loads(tool_call["function"]["arguments"])
            if not isinstance(arguments, dict):
                tool_result = ToolError(code="INVALID_ARGUMENT", message="工具参数必须是 JSON 对象")
        except json.JSONDecodeError:
            tool_result = ToolError(code="INVALID_ARGUMENT", message="工具参数不是合法的 JSON 格式")

        # --- 执行工具（照搬 loop.py）---
        if tool_result is None:
            tool_result = await execute_tool(tool_name, arguments)

        # --- 生成 tool 结果消息，放进 new_messages（不 append 到 state！）---
        content = tool_result.model_dump() if hasattr(tool_result, "model_dump") else tool_result
        if not isinstance(content, str):
            content = json.dumps(content, ensure_ascii=False)
        new_messages.append({"role": "tool", "tool_call_id": tool_call_id, "content": content})

        # --- 错误判断 + 状态更新（照搬 loop.py 第 252-281 行）---
        if isinstance(tool_result, ToolError):
            action = get_tool_error_action(tool_result.code)
            if action is ToolErrorAction.TERMINATE:
                if stop_reason is None:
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
            # 成功 → 清零重试状态
            consecutive_retries = 0
            last_error_code = None
            last_failed_call = None

    # 4. 一次性返回增量字典
    return {
        "messages": new_messages,  # reducer 自动追加 tool 结果
        "consecutive_retries": consecutive_retries,
        "last_error_code": last_error_code,
        "last_failed_call": last_failed_call,
        "stop_reason": stop_reason,
    }
def route_after_planner(state: AgentState) -> str:
    if state.get("stop_reason"):
        return "finalize"
    if state.get("answer") is not None:
        return "end"
    return "tools"


def route_after_tools(state: AgentState) -> str:
    if state.get("stop_reason"):
        return "finalize"
    if state.get("steps", 0) >= MAX_STEPS:
        return "finalize"
    return "planner"


builder = StateGraph(AgentState)
builder.add_node("planner", planner_node)
builder.add_node("tools", tools_node)
builder.add_node("finalize", finalize_node)

builder.add_edge(START, "planner")
builder.add_conditional_edges("planner", route_after_planner, {
    "tools": "tools",
    "finalize": "finalize",
    "end": END,
})
builder.add_conditional_edges("tools", route_after_tools, {
    "planner": "planner",
    "finalize": "finalize",
})
builder.add_edge("finalize", END)

graph = builder.compile(checkpointer=checkpointer)

async def run_graph(query: str, thread_id: str = "default") -> str:
    """运行三节点 LangGraph Text-to-SQL Agent。"""
    config = {"configurable": {"thread_id": thread_id}}
    snapshot = await graph.aget_state(config)

    new_messages = [{"role": "user", "content": query}]
    if not snapshot.values:
        new_messages.insert(0, {"role": "system", "content": AGENT_SYSTEM_PROMPT})

    initial_state: AgentState = {
        "messages": new_messages,
        "steps": 0,
        "consecutive_retries": 0,
        "last_error_code": None,
        "last_failed_call": None,
        "stop_reason": None,
        "answer": None,
    }
    result = await graph.ainvoke(initial_state, config=config)
    return result.get("answer", "")

if __name__ == "__main__":
    import asyncio
    from app.core.config import settings
    from app.core.logging import setup_logging

    async def main():
        print(await run_graph("北京有多少位客户？", thread_id="city_demo"))
        print(await run_graph("那上海的呢？", thread_id="city_demo"))

    asyncio.run(main())