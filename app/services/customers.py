from app.repositories.customers import list_customers
from app.repositories.customers import create_customer as CRCU
from app.repositories.customers import delete_customer as DCCU
from app.repositories.customers import update_customer as UCCU

MAX_LIMIT = 20

def get_customers(limit: int) -> list[dict]:
    if limit > MAX_LIMIT:
        limit = MAX_LIMIT
    return list_customers(limit)

def create_customer(name: str, city: str, signup_date: str) -> dict:
    return CRCU(name, city, signup_date)

def delete_customer(customer_id: int) -> int:
    return DCCU(customer_id)

def update_customer(customer_id: int, name: str, city: str, signup_date: str) -> int:
    return UCCU(customer_id, name, city, signup_date)

if __name__ == "__main__":
    print(len(get_customers(50)))