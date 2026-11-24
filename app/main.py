from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException, Query, status
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.ext.asyncio import AsyncSession

from app import crud
from app.auth import get_current_user, KeycloakUser, router as auth_router, setup_auth
from app.database import get_db, init_db, settings
from app.schemas import TodoCreate, TodoOut, TodoUpdate

STATIC_DIR = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    yield


app = FastAPI(title="Todo API", version="1.1.0", lifespan=lifespan)

setup_auth(app)
app.include_router(auth_router)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/", include_in_schema=False)
async def index():
    return FileResponse(STATIC_DIR / "index.html")


# ---------- REST API ДЛЯ ЗАДАЧ ----------

@app.get("/api/todos", response_model=list[TodoOut])
async def list_todos(
    status_filter: Literal["all", "done", "todo"] = Query("all", alias="status"),
    priority: Literal["all", "low", "normal", "high"] = "all",
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: AsyncSession = Depends(get_db),
    user: KeycloakUser = Depends(get_current_user),
):
    """Фильтры: ?status=all|done|todo&priority=all|low|normal|high"""
    return await crud.get_todos(db, user.sub, status_filter, priority, skip, limit)


@app.post("/api/todos", response_model=TodoOut, status_code=status.HTTP_201_CREATED)
async def create_todo(
    data: TodoCreate,
    db: AsyncSession = Depends(get_db),
    user: KeycloakUser = Depends(get_current_user),
):
    return await crud.create_todo(db, data, user.sub)


@app.get("/api/todos/{todo_id}", response_model=TodoOut)
async def get_todo(
    todo_id: int,
    db: AsyncSession = Depends(get_db),
    user: KeycloakUser = Depends(get_current_user),
):
    todo = await crud.get_todo(db, todo_id, user.sub)
    if not todo:
        raise HTTPException(404, "Todo not found")
    return todo


@app.patch("/api/todos/{todo_id}", response_model=TodoOut)
async def update_todo(
    todo_id: int,
    data: TodoUpdate,
    db: AsyncSession = Depends(get_db),
    user: KeycloakUser = Depends(get_current_user),
):
    todo = await crud.get_todo(db, todo_id, user.sub)
    if not todo:
        raise HTTPException(404, "Todo not found")
    return await crud.update_todo(db, todo, data)


@app.delete("/api/todos/{todo_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_todo(
    todo_id: int,
    db: AsyncSession = Depends(get_db),
    user: KeycloakUser = Depends(get_current_user),
):
    todo = await crud.get_todo(db, todo_id, user.sub)
    if not todo:
        raise HTTPException(404, "Todo not found")
    await crud.delete_todo(db, todo)


@app.get("/api/me")
async def me(user: KeycloakUser = Depends(get_current_user)):
    return {
        "username": user.username,
        "sub": user.sub,
        "roles": user.roles,
        "is_guest": user.is_guest,
        "keycloak_enabled": settings.KEYCLOAK_ENABLED,
    }
