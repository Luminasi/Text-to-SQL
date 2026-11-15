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

from app.schemas.customers import CustomerQuery, CustomerResponse
from app.services.customers import get_customers

router = APIRouter()


@router.get("/customers", response_model=list[CustomerResponse])
async def customers(query: CustomerQuery = Depends()):

    return get_customers(query.limit)