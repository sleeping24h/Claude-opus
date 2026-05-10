from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.v1 import auth, todos
from app.core.database import engine
from app.models import Base


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Dev-only auto-create; production should use Alembic migrations.
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    await engine.dispose()


app = FastAPI(title="Todo API", version="0.1.0", lifespan=lifespan)
app.include_router(auth.router, prefix="/api/v1/auth", tags=["auth"])
app.include_router(todos.router, prefix="/api/v1/todos", tags=["todos"])


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
