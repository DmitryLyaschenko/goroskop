# app/api/main.py
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.routes import router as api_router, init_history_db
from app.db.accounts import init_accounts_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    """При старте создаём таблицы истории и пустые таблицы учёта."""
    init_history_db()
    init_accounts_db()
    yield


app = FastAPI(title="Гороскоп API", lifespan=lifespan)
app.include_router(api_router, prefix="/api")
