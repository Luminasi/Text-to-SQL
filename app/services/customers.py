from app.repositories.customers import list_customers

MAX_LIMIT = 20


def get_customers(limit: int) -> list[dict]:
    if limit > MAX_LIMIT:
        limit = MAX_LIMIT
    return list_customers(limit)

if __name__ == "__main__":
    print(len(get_customers(50)))