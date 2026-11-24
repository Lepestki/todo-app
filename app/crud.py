from typing import Optional
from sqlalchemy import case, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from app.models import Todo
from app.schemas import TodoCreate, TodoUpdate

PRIORITY_WEIGHT = case(
    {"high": 3, "normal": 2, "low": 1}, value=Todo.priority, else_=0
)


async def get_todos(
    db: AsyncSession,
    owner_sub: str,
    status: str = "all",
    priority: str = "all",
    skip: int = 0,
    limit: int = 100,
) -> list[Todo]:
    stmt = select(Todo).where(Todo.owner_sub == owner_sub)
    if status == "done":
        stmt = stmt.where(Todo.is_done.is_(True))
    elif status == "todo":
        stmt = stmt.where(Todo.is_done.is_(False))
    if priority != "all":
        stmt = stmt.where(Todo.priority == priority)
    # сначала срочные, внутри — новые сверху
    stmt = stmt.order_by(PRIORITY_WEIGHT.desc(), Todo.created_at.desc())
    stmt = stmt.offset(skip).limit(limit)
    result = await db.execute(stmt)
    return list(result.scalars().all())


async def get_todo(db: AsyncSession, todo_id: int, owner_sub: str) -> Optional[Todo]:
    result = await db.execute(
        select(Todo).where(Todo.id == todo_id, Todo.owner_sub == owner_sub)
    )
    return result.scalar_one_or_none()


async def create_todo(db: AsyncSession, data: TodoCreate, owner_sub: str) -> Todo:
    todo = Todo(**data.model_dump(), owner_sub=owner_sub)
    db.add(todo)
    await db.commit()
    await db.refresh(todo)
    return todo


async def update_todo(db: AsyncSession, todo: Todo, data: TodoUpdate) -> Todo:
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(todo, key, value)
    await db.commit()
    await db.refresh(todo)
    return todo


async def claim_todos(db: AsyncSession, old_owner: str, new_owner: str) -> None:
    """Переносит задачи гостя на аккаунт пользователя после входа."""
    await db.execute(
        update(Todo).where(Todo.owner_sub == old_owner).values(owner_sub=new_owner)
    )
    await db.commit()


async def delete_todo(db: AsyncSession, todo: Todo) -> None:
    await db.delete(todo)
    await db.commit()
