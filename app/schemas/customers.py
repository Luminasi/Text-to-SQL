from pydantic import BaseModel, Field


class CustomerQuery(BaseModel):
    limit: int = Field(default=20, ge=1, le=500, description="返回的行数，默认 20，最大 500")


class CustomerResponse(BaseModel):
    customer_id: int = Field(description="客户 ID")
    name: str = Field(description="客户姓名")
    city: str = Field(description="所在城市")
    signup_date: str = Field(description="注册日期")

class CustomerCreate(BaseModel):
    name: str = Field(min_length=1,  description="客户姓名")
    city: str = Field(description="所在城市")
    signup_date: str = Field(description="注册日期")

class CustomerUpdate(BaseModel):
    name: str = Field(min_length=1, description="客户姓名")
    city: str = Field(description="所在城市")
    signup_date: str = Field(description="注册日期")
