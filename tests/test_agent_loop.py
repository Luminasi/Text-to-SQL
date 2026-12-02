"""手写 Agent Loop 的核心可靠性单元测试（Mock LLM，不发起真实网络请求）。"""

import asyncio
from types import SimpleNamespace

from app.agent import loop


def _make_response(content: str | None = None, tool_calls: list | None = None, total_tokens: int = 100):
    """构造与 OpenAI ChatCompletion 兼容的轻量假响应对象。"""
    message = SimpleNamespace(content=content, tool_calls=tool_calls)
    choice = SimpleNamespace(message=message)
    usage = SimpleNamespace(
        prompt_tokens=total_tokens // 2,
        completion_tokens=total_tokens - total_tokens // 2,
        total_tokens=total_tokens,
    )
    return SimpleNamespace(choices=[choice], usage=usage)


def _make_tool_call(tc_id: str, name: str, arguments: str):
    return SimpleNamespace(
        id=tc_id,
        type="function",
        function=SimpleNamespace(name=name, arguments=arguments),
    )


def test_multi_tool_calls_in_single_turn(monkeypatch):
    """同一轮返回多个 tool_calls 时，应全部执行并将结果成对回填。"""
    responses = [
        _make_response(
            tool_calls=[
                _make_tool_call("tc_1", "get_schema", '{"table": "customers"}'),
                _make_tool_call("tc_2", "get_schema", '{"table": "orders"}'),
            ]
        ),
        _make_response(content="已获取两张表的结构。"),
    ]
    seen_messages: list[list] = []

    async def fake_call_llm(messages):
        seen_messages.append(list(messages))
        return responses.pop(0)

    monkeypatch.setattr(loop, "call_llm", fake_call_llm)

    answer = asyncio.run(loop.run_loop("查看 customers 和 orders 的表结构"))
    assert answer == "已获取两张表的结构。"
    # 第二轮发给 LLM 的历史里，应包含 1 条 system、1 条 user、1 条 assistant、2 条 tool
    assert len(seen_messages[1]) == 5
    tool_msgs = [m for m in seen_messages[1] if m.get("role") == "tool"]
    assert [m["tool_call_id"] for m in tool_msgs] == ["tc_1", "tc_2"]


def test_invalid_json_arguments_recovers_via_retry(monkeypatch):
    """LLM 吐出残缺 JSON 时不应崩溃，而是转为 INVALID_ARGUMENT 让其自纠。"""
    responses = [
        _make_response(
            tool_calls=[_make_tool_call("tc_bad", "get_schema", '{"table": "cust')]
        ),
        _make_response(
            tool_calls=[_make_tool_call("tc_ok", "get_schema", '{"table": "customers"}')]
        ),
        _make_response(content="customers 表包含 4 个字段。"),
    ]

    async def fake_call_llm(messages):
        return responses.pop(0)

    monkeypatch.setattr(loop, "call_llm", fake_call_llm)

    answer = asyncio.run(loop.run_loop("查一下 customers 表"))
    assert answer == "customers 表包含 4 个字段。"


def test_duplicate_failed_call_stops_immediately(monkeypatch):
    """确定性错误一字不改重复发送时，应触发去重熔断而不是耗尽所有步数。"""
    call_count = 0
    stop_reasons: list[str] = []

    async def fake_call_llm(messages):
        nonlocal call_count
        call_count += 1
        return _make_response(
            tool_calls=[_make_tool_call(f"tc_{call_count}", "execute_readonly_sql", '{"sql": ""}')]
        )

    async def fake_finalize(messages, reason: str):
        stop_reasons.append(reason)
        return f"stopped: {reason}"

    monkeypatch.setattr(loop, "call_llm", fake_call_llm)
    monkeypatch.setattr(loop, "finalize_after_stop", fake_finalize)

    result = asyncio.run(loop.run_loop("随便查点什么"))
    assert call_count == 2
    assert len(stop_reasons) == 1
    assert "重复了完全相同的无效调用" in stop_reasons[0]
    assert result.startswith("stopped:")


def test_token_budget_stops_before_tool_execution(monkeypatch):
    """累计 Token 超过 MAX_TOKEN_BUDGET 时，应在执行工具前熔断收尾。"""
    executed = False
    stop_reasons: list[str] = []

    async def fake_call_llm(messages):
        return _make_response(
            tool_calls=[_make_tool_call("tc_1", "get_schema", '{"table": "customers"}')],
            total_tokens=loop.MAX_TOKEN_BUDGET + 100,
        )

    async def fake_execute_tool(tool_name, arguments):
        nonlocal executed
        executed = True
        return None

    async def fake_finalize(messages, reason: str):
        stop_reasons.append(reason)
        return f"budget_stopped: {reason}"

    monkeypatch.setattr(loop, "call_llm", fake_call_llm)
    monkeypatch.setattr(loop, "execute_tool", fake_execute_tool)
    monkeypatch.setattr(loop, "finalize_after_stop", fake_finalize)

    result = asyncio.run(loop.run_loop("统计客户数量"))
    assert executed is False
    assert len(stop_reasons) == 1
    assert "Token 预算已耗尽" in stop_reasons[0]
    assert result.startswith("budget_stopped:")
