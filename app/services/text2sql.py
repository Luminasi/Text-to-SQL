def generate_sql(question: str, max_rows: int) -> str:
    return f"SELECT * FROM some_table -- {question}\nLIMIT {max_rows};"
