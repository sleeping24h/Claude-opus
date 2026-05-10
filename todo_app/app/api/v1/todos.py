from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.user import User
from app.repositories.todo_repo import TodoRepository
from app.schemas.todo import TodoCreate, TodoOut, TodoUpdate
from app.services.todo_service import TodoService

router = APIRouter()


def get_service(db: AsyncSession = Depends(get_db)) -> TodoService:
    return TodoService(TodoRepository(db))


@router.get("/", response_model=list[TodoOut])
async def list_todos(
    user: User = Depends(get_current_user),
    svc: TodoService = Depends(get_service),
):
    return await svc.list(user.id)


@router.post("/", response_model=TodoOut, status_code=status.HTTP_201_CREATED)
async def create_todo(
    data: TodoCreate,
    user: User = Depends(get_current_user),
    svc: TodoService = Depends(get_service),
):
    return await svc.create(user.id, data)


@router.patch("/{todo_id}", response_model=TodoOut)
async def update_todo(
    todo_id: int,
    data: TodoUpdate,
    user: User = Depends(get_current_user),
    svc: TodoService = Depends(get_service),
):
    return await svc.update(todo_id, user.id, data)


@router.delete("/{todo_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_todo(
    todo_id: int,
    user: User = Depends(get_current_user),
    svc: TodoService = Depends(get_service),
):
    await svc.delete(todo_id, user.id)
