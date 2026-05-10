from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.todo import Todo


class TodoRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def list_for_user(self, owner_id: int) -> list[Todo]:
        result = await self.db.execute(
            select(Todo).where(Todo.owner_id == owner_id).order_by(Todo.id.desc())
        )
        return list(result.scalars().all())

    async def get(self, todo_id: int, owner_id: int) -> Todo | None:
        result = await self.db.execute(
            select(Todo).where(Todo.id == todo_id, Todo.owner_id == owner_id)
        )
        return result.scalar_one_or_none()

    async def create(self, *, owner_id: int, title: str, description: str | None) -> Todo:
        todo = Todo(owner_id=owner_id, title=title, description=description)
        self.db.add(todo)
        await self.db.commit()
        await self.db.refresh(todo)
        return todo

    async def update(self, todo: Todo, **fields) -> Todo:
        for k, v in fields.items():
            if v is not None:
                setattr(todo, k, v)
        await self.db.commit()
        await self.db.refresh(todo)
        return todo

    async def delete(self, todo: Todo) -> None:
        await self.db.delete(todo)
        await self.db.commit()
