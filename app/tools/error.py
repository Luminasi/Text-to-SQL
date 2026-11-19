"""工具层的结构化错误模型。"""

from pydantic import BaseModel, ConfigDict, Field


class ToolError(BaseModel):
    """工具调用失败时返回的错误结构。"""

    model_config = ConfigDict(extra="forbid")

    code: str = Field(min_length=1, description="机器可识别的错误代码")
    message: str = Field(min_length=1, description="给人和 Agent 阅读的错误说明")
