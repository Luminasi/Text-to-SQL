from fastapi import FastAPI
from app.api.routes import query
from app.api.routes import health

app = FastAPI(title="Text-to-SQL")
app.include_router(query.router)
app.include_router(health.router)