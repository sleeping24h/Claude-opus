from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class TodoCreate(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=1024)


class TodoUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=1024)
    is_done: bool | None = None


class TodoOut(BaseModel):
    id: int
    title: str
    description: str | None
    is_done: bool
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)
