import sqlite3
from contextlib import closing

from app.db import DB_FILE



def list_customers(limit:int):
    with closing(sqlite3.connect(DB_FILE)) as conn:
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        cur.execute("SELECT customer_id, name, city, signup_date FROM customers limit ?", (limit,))
        return [dict(row) for row in cur.fetchall()]

if __name__ == '__main__':
    for customer in list_customers(50):
        print(customer["customer_id"], customer["name"], customer["city"], customer["signup_date"])
