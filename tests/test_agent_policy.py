# 策略表（错误码 -> Agent 应对动作）的守卫测试。
# 业务约定：新增/修改错误码的应对策略时，必须改 TOOL_ERROR_ACTIONS 表；
# 下面测试把「表」当作唯一真相来源，防止函数实现与表漂移。

from app.agent.policy import (
    DEFAULT_TOOL_ERROR_ACTION,
    MAX_RETRY_STEP,
    TOOL_ERROR_ACTIONS,
    ToolErrorAction,
    get_max_retry_step,
    get_tool_error_action,
)


# 测试目标：表中登记的每个错误码，get_tool_error_action 返回的结果必须与表一一对应。
# 只要有人改表忘改函数（或反之），这里立刻被抓出来。
def test_table_entries_match_lookup():
    for code, expected in TOOL_ERROR_ACTIONS.items():
        assert get_tool_error_action(code) is expected


# 测试目标：当前业务拍板的三个「直接终止」错误码保持不变。
# TABLE_NOT_FOUND：模型在猜不存在的表；UNKNOWN_TOOL：请求了不存在的工具；
# NOT_READONLY：越界写操作；INTERNAL_ERROR：内部异常不可恢复。
def test_terminate_codes():
    terminate_codes = {
        "TABLE_NOT_FOUND",
        "UNKNOWN_TOOL",
        "NOT_READONLY",
        "INTERNAL_ERROR",
    }
    for code in terminate_codes:
        assert get_tool_error_action(code) is ToolErrorAction.TERMINATE


# 测试目标：超时与可修正类错误允许重试，不让 Agent 因一次失败就放弃。
def test_retry_codes():
    retry_codes = {
        "TOOL_TIMEOUT",
        "INVALID_SQL",
        "SQL_EXECUTION_ERROR",
        "INVALID_ARGUMENT",
    }
    for code in retry_codes:
        assert get_tool_error_action(code) is ToolErrorAction.RETRY


# 测试目标：未登记的错误码回退到默认动作（当前为 TERMINATE），
# 新错误码上线时若忘记登记，不至于无限重试。
def test_unregistered_code_falls_back_to_default():
    for code in ("SOME_FUTURE_CODE", ""):
        assert get_tool_error_action(code) is DEFAULT_TOOL_ERROR_ACTION
        assert get_tool_error_action(code) is ToolErrorAction.TERMINATE


# 测试目标：动作只能来自 RETRY / TERMINATE 两个成员，
# 防手抖写错字符串导致 loop 分支永远走不到。
def test_action_is_enum_member():
    for action in TOOL_ERROR_ACTIONS.values():
        assert action in {ToolErrorAction.RETRY, ToolErrorAction.TERMINATE}
        assert action.value in {"retry", "terminate"}


# 测试目标：配额表中登记的每个错误码，get_max_retry_step 返回结果必须与表一一对应。
# 防止改表忘改函数（或反之）。
def test_retry_steps_match_lookup():
    for code, expected in MAX_RETRY_STEP.items():
        assert get_max_retry_step(code) == expected


# 测试目标：未登记的错误的配额为 0（不许重试），
# 让那些不属于 RETRY 分支的错误码不至于在新代码里拿到过大的重试预算。
def test_unregistered_code_gets_zero_steps():
    for code in ("SOME_FUTURE_CODE", ""):
        assert get_max_retry_step(code) == 0