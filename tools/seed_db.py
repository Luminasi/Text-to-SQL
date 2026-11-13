import random
import sqlite3
from pathlib import Path
from datetime import date, timedelta

# 全脚本随机序列只固定这一次，保证结果可复现
random.seed(42)

DB_PATH = Path(__file__).resolve().parent.parent / "data"  # 按你的目录结构调整

DB_PATH.mkdir(parents=True, exist_ok=True)

conn = sqlite3.connect(DB_PATH/"sales.db")

# 开启外键约束（需在连接后、建表前执行）
conn.execute("PRAGMA foreign_keys = ON")

cur = conn.cursor()

cur.execute("DROP TABLE IF EXISTS order_items")
cur.execute("DROP TABLE IF EXISTS orders")
cur.execute("DROP TABLE IF EXISTS products")
cur.execute("DROP TABLE IF EXISTS customers")

cur.execute("""
    CREATE TABLE customers (
    customer_id  INTEGER PRIMARY KEY,
    name         TEXT,
    city         TEXT,
    signup_date  TEXT
);
""")

cur.execute("""
    CREATE TABLE products (
    product_id   INTEGER PRIMARY KEY,
    name         TEXT,
    category     TEXT,
    unit_price   REAL
);
""")

cur.execute("""
    CREATE TABLE orders (
    order_id    INTEGER PRIMARY KEY,
    customer_id  INTEGER REFERENCES customers(customer_id),
    order_date   TEXT,
    status       TEXT
   )
""")

cur.execute("""
    CREATE TABLE order_items (
    item_id       INTEGER PRIMARY KEY,
    order_id      INTEGER REFERENCES orders(order_id),
    product_id  INTEGER REFERENCES products(product_id),
    quantity  INTEGER,
    unit_price_at_purchase  REAL
   )
""")

cur.executemany(
    "INSERT INTO customers (customer_id, name, city, signup_date) VALUES (?, ?, ?, ?)",
    [
        (1, "王瑞杰", "运城", "2023-01-01"),
        (2, "苏奕宸", "太原", "2023-02-01"),
        (3, "高恺", "北京", "2023-03-01"),
        (4, "李文博", "上海", "2023-04-01"),
        (5, "赵思琪", "深圳", "2023-05-01"),
        (6, "陈嘉豪", "广州", "2023-06-01"),
        (7, "刘雨桐", "杭州", "2023-07-01"),
        (8, "杨子轩", "成都", "2023-08-01"),
        (9, "周梦瑶", "西安", "2023-09-01"),
        (10, "吴浩然", "武汉", "2023-10-01"),
        (11, "郑欣怡", "南京", "2023-11-01"),
        (12, "孙宇鹏", "天津", "2023-12-01"),
        (13, "马晓彤", "重庆", "2024-01-01"),
        (14, "朱俊哲", "苏州", "2024-02-01"),
        (15, "胡雅静", "郑州", "2024-03-01"),
        (16, "郭志强", "长沙", "2024-04-01"),
        (17, "林诗涵", "青岛", "2024-05-01"),
        (18, "何俊峰", "沈阳", "2024-06-01"),
        (19, "罗婉婷", "大连", "2024-07-01"),
        (20, "梁明轩", "泉州", "2024-08-01"),
    ],
)

# 五个品类及其数量：家电8、数码8、服饰7、食品6、家居1，合计30；家居故意只给1个留缺口
categories = [
    ("家电", 8),
    ("数码", 8),
    ("服饰", 7),
    ("食品", 6),
    ("家居", 1),
]
# 8 个款式，按顺序分配给每个品类
styles = ["入门款", "标准款", "进阶款", "旗舰款", "轻享版", "专业款", "经典款", "旅行款"]

product_rows = []
for category, qty in categories:
    for i in range(qty):
        product_rows.append((
            len(product_rows) + 1,  # 用列表长度作为自增商品 id，从 1 开始
            f"{category}{styles[i]}",
            category,
            round(random.uniform(19.9, 2999.0), 1),
        ))

cur.executemany(
    "INSERT INTO products (product_id, name, category, unit_price) VALUES (?, ?, ?, ?)",
    product_rows,
)

orders_rows = []
for i in range(200):
    r = random.random()          # 每个订单只取一个随机数，固定下来好判断
    if r < 0.8:
        status = "completed"
    elif r < 0.9:
        status = "pending"
    elif r < 0.95:
        status = "cancelled"
    else:
        status = "refunded"

    time_start = date(2024, 1, 1)
    time_end = date(2026, 10, 31)
    order_date = time_start + timedelta(days=random.randint(0, (time_end - time_start).days))
    order_date_str = order_date.isoformat()

    orders_rows.append((
        len(orders_rows) + 1,  # 用列表长度作为自增订单 id，从 1 开始
        random.randint(1, 18),  # 随机分配客户
        # 日期落在 2024-01-01 ~ 2026-10-31 之间，随机分布。
        order_date_str,
        status,
    ))

cur.executemany(
    "INSERT INTO orders (order_id, customer_id, order_date, status) VALUES (?, ?, ?, ?)",
    orders_rows,
)

order_items_rows = []
单价表 = {row[0]: row[3] for row in product_rows}

for order_id in range(1, 201):                 # 外：每张订单
    条数 = random.choice([1, 2, 2, 2, 3])       # 这单有几行明细
    商品ids = random.sample(range(1, 31), 条数)  # 这单买哪几种，不重复
    for product_id in 商品ids:                 # 内：每条明细
        order_items_rows.append((
            len(order_items_rows) + 1,         # item_id
            order_id,
            product_id,
            random.randint(1, 5),              # quantity：每行买几件
            单价表[product_id],
        ))

# 故意留 3 单「同一单、同一商品出现两行」，给 COUNT(DISTINCT) 用
for 订单 in (1, 2, 3):
    原行 = next(r for r in order_items_rows if r[1] == 订单)
    order_items_rows.append((len(order_items_rows) + 1, 订单, 原行[2], 3, 原行[4]))

cur.executemany(
    "INSERT INTO order_items (item_id, order_id, product_id, quantity, unit_price_at_purchase) VALUES (?, ?, ?, ?, ?)",
    order_items_rows,
)


conn.commit()

print(conn.execute("SELECT COUNT(*), COUNT(DISTINCT order_id) FROM order_items").fetchone())


print(conn.execute("SELECT n, COUNT(*) FROM (SELECT order_id, COUNT(*) n FROM order_items GROUP BY order_id) GROUP BY n").fetchall())


print(conn.execute("SELECT order_id, product_id, COUNT(*) c FROM order_items GROUP BY order_id, product_id HAVING c > 1").fetchall())


print(conn.execute("SELECT COUNT(*) FROM order_items oi JOIN products p ON oi.product_id = p.product_id").fetchone()[0])


conn.close()