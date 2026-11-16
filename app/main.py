from fastapi import FastAPI
from app.api.routes import query
from app.api.routes import health
from app.api.routes import customers
from app.api.routes import memory

app = FastAPI(title="Text-to-SQL")
app.include_router(query.router)
app.include_router(health.router)
app.include_router(customers.router)
app.include_router(memory.router)
