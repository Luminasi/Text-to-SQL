import sqlite3
from contextlib import closing



from app.db import DB_FILE



def list_customers(limit:int):
    with closing(sqlite3.connect(DB_FILE)) as conn:
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        cur.execute("SELECT customer_id, name, city, signup_date FROM customers limit ?", (limit,))
        return [dict(row) for row in cur.fetchall()]

def create_customer(name, city, signup_date):
    with closing(sqlite3.connect(DB_FILE)) as conn:
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        cur.execute("INSERT INTO customers (name, city, signup_date) VALUES (?, ?, ?)", (name, city, signup_date))
        conn.commit()
        cur.execute("SELECT customer_id, name, city, signup_date FROM customers WHERE customer_id = ?", (cur.lastrowid,))
        return dict(cur.fetchone())

def delete_customer (customer_id:int) -> int:
    with closing(sqlite3.connect(DB_FILE)) as conn:
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        cur.execute("DELETE FROM customers WHERE customer_id = ?", (customer_id,))
        conn.commit()
        return cur.rowcount

def update_customer(customer_id:int, name:str, city:str, signup_date:str) -> int:
    with closing(sqlite3.connect(DB_FILE)) as conn:
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        cur.execute("UPDATE customers SET name = ?, city = ?, signup_date = ? WHERE customer_id = ?", (name, city, signup_date, customer_id))
        conn.commit()
        return cur.rowcount

if __name__ == '__main__':
    print(delete_customer(90))
