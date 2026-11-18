# from fastapi import APIRouter
# from app.schemas.customers import CustomerQuery, CustomerResponse
# from app.services.customers import get_customers
#
# router = APIRouter()
#
# @router.get("/customers", response_model=CustomerResponse)
# async def customers(query: CustomerQuery = CustomerQuery()):
#
#     return get_customers(query.limit)

from fastapi import APIRouter, Depends

from app.schemas.customers import CustomerQuery, CustomerResponse, CustomerCreate, CustomerUpdate
from app.services.customers import get_customers, create_customer as create_customer_service, delete_customer as delete_customer_service, update_customer as update_customer_service
from app.core.exceptions import AppError

router = APIRouter()


@router.get("/customers", response_model=list[CustomerResponse])
async def customers(query: CustomerQuery = Depends()):
    return get_customers(query.limit)

@router.post("/customers", response_model=CustomerResponse, status_code=201)
async def create_customer(customer_create: CustomerCreate):
    return create_customer_service(customer_create.name, customer_create.city, customer_create.signup_date)

@router.delete("/customers/{customer_id}", status_code=204)
async def delete_customer(customer_id: int):
    count = delete_customer_service(customer_id)
    if count == 0:
        raise AppError("CUSTOMER_NOT_FOUND", "客户不存在", 404)

@router.put("/customers/{customer_id}", status_code=204)
async def update_customer(customer_update:CustomerUpdate,customer_id:int ):
    count = update_customer_service(customer_id, customer_update.name, customer_update.city,customer_update.signup_date)
    if count == 0:
        raise AppError("CUSTOMER_NOT_FOUND", "客户不存在", 404)