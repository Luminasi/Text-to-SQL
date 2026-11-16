from pydantic import BaseModel, Field
from typing import Literal

class MessageIn(BaseModel):
    user: str = Field(min_length=1, description="用户这句话")
    assistant: str = Field(min_length=1, description="助手这一轮回复")

class MessageOut(BaseModel):
    role: Literal["user", "assistant"] = Field(description="说话方")
    content: str = Field(description="原文")
    at: str = Field(description="带时区偏移的 ISO 时间，一轮两条共用一个")

class AddResult(BaseModel):
    added: bool = Field(description="是否真的写入；重复的一轮返回 false")
