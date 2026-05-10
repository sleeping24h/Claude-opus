from fastapi import HTTPException, status

from app.models.todo import Todo
from app.repositories.todo_repo import TodoRepository
from app.schemas.todo import TodoCreate, TodoUpdate


class TodoService:
    def __init__(self, repo: TodoRepository) -> None:
        self.repo = repo

    async def list(self, owner_id: int) -> list[Todo]:
        return await self.repo.list_for_user(owner_id)

    async def create(self, owner_id: int, data: TodoCreate) -> Todo:
        return await self.repo.create(
            owner_id=owner_id, title=data.title, description=data.description
        )

    async def _get_or_404(self, todo_id: int, owner_id: int) -> Todo:
        todo = await self.repo.get(todo_id, owner_id)
        if todo is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Todo not found")
        return todo

    async def update(self, todo_id: int, owner_id: int, data: TodoUpdate) -> Todo:
        todo = await self._get_or_404(todo_id, owner_id)
        return await self.repo.update(todo, **data.model_dump(exclude_unset=True))

    async def delete(self, todo_id: int, owner_id: int) -> None:
        todo = await self._get_or_404(todo_id, owner_id)
        await self.repo.delete(todo)
