"""Agent 运行策略。"""
from enum import Enum

class ToolErrorAction(str,Enum):
    """工具出错后，让Agent采取对应的策略"""
    RETRY = "retry"
    TERMINATE = "terminate"

TOOL_ERROR_ACTIONS: dict[str, ToolErrorAction] = {
    # 表不存在：模型最可能是在猜不存在的表，直接终止
    "TABLE_NOT_FOUND": ToolErrorAction.TERMINATE,
    # Agent 请求了不存在的工具：配置/提示词层面的故障，无法恢复
    "UNKNOWN_TOOL": ToolErrorAction.TERMINATE,
    # 非只读语句被拦截：越界行为，立即终止
    "NOT_READONLY": ToolErrorAction.TERMINATE,
    # 查询超时：多为瞬时问题，允许再次请求工具调用
    "TOOL_TIMEOUT": ToolErrorAction.RETRY,
    # 工具内部异常：无法确认是否可恢复，直接终止
    "INTERNAL_ERROR": ToolErrorAction.TERMINATE,
    # SQL 写错 / 执行报错 / 参数不合法：模型可以修正后重试
    "INVALID_SQL": ToolErrorAction.RETRY,
    "SQL_EXECUTION_ERROR": ToolErrorAction.RETRY,
    "INVALID_ARGUMENT": ToolErrorAction.RETRY,
}

MAX_RETRY_STEP : dict[str, int] = {
    # 查询超时，多为瞬时问题，允许再次请求工具调用
    "TOOL_TIMEOUT":3,
    # SQL 写错（语法/结构）
    "INVALID_SQL":2,
    # SQL 执行报错
    "SQL_EXECUTION_ERROR":2,
    # 工具参数不合法
    "INVALID_ARGUMENT":1,
}

DEFAULT_TOOL_ERROR_ACTION = ToolErrorAction.TERMINATE

def get_tool_error_action(code: str) -> ToolErrorAction:
    """根据错误码返回 Agent 应对动作。"""
    return TOOL_ERROR_ACTIONS.get(code, DEFAULT_TOOL_ERROR_ACTION)

def get_max_retry_step(code: str) -> int:
    """根据错误码返回最大重试次数。"""
    return MAX_RETRY_STEP.get(code, 0)

AGENT_SYSTEM_PROMPT = """
你是一个基于 SQLite 数据库的 Text-to-SQL Agent。

当前允许访问的业务表只有：
- customers：客户信息
- products：产品信息
- orders：订单信息
- order_items：订单明细信息

执行规则：
1. 用户没有明确表名时，只能从上述表中选择，不要猜测 customer、client、users 等不存在的表名。
2. 生成 SQL 前，优先调用 get_schema 确认表字段。
3. 只能生成 SQLite 语法的只读 SELECT 查询。
4. 不要使用 information_schema、SHOW TABLES、DATABASE() 等其他数据库的语法。
"""
