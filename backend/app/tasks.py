from datetime import date, datetime
from typing import Annotated, TypedDict
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response
from pydantic import BaseModel, ConfigDict, StringConstraints, with_config
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.auth import require_user
from app.db.models import Task, TaskStatus, User
from app.db.session import DatabaseSession
from app.errors import ApiError, ErrorResponse
from app.users import UserSummary

router = APIRouter(
    prefix="/tasks",
    tags=["Tasks"],
    dependencies=[Depends(require_user)],
    responses={401: {"model": ErrorResponse}},
)
Title = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)
]
Description = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)
]


class TaskCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Title
    description: Description
    status: TaskStatus
    deadline: date
    assignee_id: UUID


@with_config(ConfigDict(extra="forbid", json_schema_extra={"minProperties": 1}))
class TaskUpdate(TypedDict, total=False):
    title: Title
    description: Description
    status: TaskStatus
    deadline: date
    assignee_id: UUID


class TaskDetails(TaskCreate):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    assignee: UserSummary
    created_at: datetime
    updated_at: datetime


class TaskPage(BaseModel):
    items: list[TaskDetails]
    total: int
    page: int
    page_size: int


def require_assignee(session: Session, assignee_id: UUID) -> User:
    assignee = session.get(User, assignee_id)
    if assignee is None:
        raise ApiError(
            422,
            "validation_error",
            "Penanggung jawab tidak ditemukan.",
            fields={"assignee_id": "Pilih pengguna yang tersedia."},
        )
    return assignee


def get_task_or_error(session: Session, task_id: UUID) -> Task:
    task = session.scalar(
        select(Task).options(joinedload(Task.assignee)).where(Task.id == task_id)
    )
    if task is None:
        raise ApiError(404, "task_not_found", "Tugas tidak ditemukan.")
    return task


@router.get("", response_model=TaskPage)
def list_tasks(
    session: DatabaseSession,
    q: Annotated[str | None, Query(max_length=120)] = None,
    status: TaskStatus | None = None,
    assignee_id: UUID | None = None,
    page: Annotated[int, Query(ge=1, le=1_000_000)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 25,
):
    filters = []
    if q and (term := q.strip()):
        filters.append(
            Task.title.icontains(term, autoescape=True)
            | Task.description.icontains(term, autoescape=True)
        )
    if status is not None:
        filters.append(Task.status == status)
    if assignee_id is not None:
        filters.append(Task.assignee_id == assignee_id)

    total = session.scalar(select(func.count()).select_from(Task).where(*filters))
    query = (
        select(Task)
        .options(joinedload(Task.assignee))
        .where(*filters)
        .order_by(Task.deadline, Task.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    return {
        "items": session.scalars(query).all(),
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.post("", status_code=201, response_model=TaskDetails)
def create_task(payload: TaskCreate, session: DatabaseSession) -> Task:
    assignee = require_assignee(session, payload.assignee_id)
    task = Task(**payload.model_dump(), assignee=assignee)
    session.add(task)
    session.commit()
    return task


@router.get(
    "/{task_id}", response_model=TaskDetails, responses={404: {"model": ErrorResponse}}
)
def get_task(task_id: UUID, session: DatabaseSession) -> Task:
    return get_task_or_error(session, task_id)


@router.patch(
    "/{task_id}", response_model=TaskDetails, responses={404: {"model": ErrorResponse}}
)
def update_task(task_id: UUID, payload: TaskUpdate, session: DatabaseSession) -> Task:
    if not payload:
        raise ApiError(
            422, "validation_error", "Kirim setidaknya satu field yang ingin diubah."
        )

    task = get_task_or_error(session, task_id)
    changes = dict(payload)
    if "assignee_id" in changes:
        task.assignee = require_assignee(session, changes.pop("assignee_id"))
    for field, value in changes.items():
        setattr(task, field, value)
    session.commit()
    return task


@router.delete("/{task_id}", status_code=204, responses={404: {"model": ErrorResponse}})
def delete_task(task_id: UUID, session: DatabaseSession) -> Response:
    task = get_task_or_error(session, task_id)
    session.delete(task)
    session.commit()
    return Response(status_code=204)
