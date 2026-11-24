"""工具层共享的访问策略。"""

ALLOWED_TABLES = frozenset(
    {
        "customers",
        "products",
        "orders",
        "order_items",
    }
)
