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

from app.schemas.customers import CustomerQuery, CustomerResponse, CustomerCreate
from app.services.customers import get_customers, create_customer

router = APIRouter()


@router.get("/customers", response_model=list[CustomerResponse])
async def customers(query: CustomerQuery = Depends()):
    return get_customers(query.limit)

@router.post("/customers", response_model=CustomerResponse, status_code=201)
async def customers(customer_create: CustomerCreate):
    return create_customer(customer_create.name, customer_create.city, customer_create.signup_date)
