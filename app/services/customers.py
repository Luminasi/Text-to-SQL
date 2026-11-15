from app.repositories.customers import list_customers
from app.repositories.customers import create_customer as CRCU

MAX_LIMIT = 20


def get_customers(limit: int) -> list[dict]:
    if limit > MAX_LIMIT:
        limit = MAX_LIMIT
    return list_customers(limit)

def create_customer(name: str, city: str, signup_date: str) -> dict:
    return CRCU(name, city, signup_date)

if __name__ == "__main__":
    print(len(get_customers(50)))