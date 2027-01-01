from collections.abc import Callable, Sequence
from datetime import date, datetime
from typing import Annotated, Literal
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Body, Depends, Request
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy import func, select
from sqlalchemy.orm import joinedload

from app import api_docs as docs
from app.auth import require_user
from app.chat.provider import ChatIntent, get_classifier
from app.config import Settings, get_settings
from app.db.models import Task, TaskStatus, User
from app.db.session import DatabaseSession

router = APIRouter(
    prefix="/chat",
    tags=["Chat"],
    responses={
        401: docs.UNAUTHORIZED,
        429: docs.RATE_LIMITED,
        503: docs.error("chat_unavailable", "Provider chatbot belum dikonfigurasi."),
    },
)


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    message: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)
    ]


class ChatTask(BaseModel):
    id: UUID
    title: str
    status: TaskStatus
    deadline: date
    assignee: str


class ChatData(BaseModel):
    count: int | None = None
    tasks: list[ChatTask] = Field(default_factory=list)

    @classmethod
    def from_tasks(cls, rows: Sequence[Task]):
        tasks = [
            ChatTask(
                id=task.id,
                title=task.title,
                status=task.status,
                deadline=task.deadline,
                assignee=task.assignee.display_name,
            )
            for task in rows
        ]
        return cls(count=len(tasks), tasks=tasks)


class ChatResponse(BaseModel):
    kind: Literal["answer", "clarification", "unsupported"] = "answer"
    answer: str
    data: ChatData = Field(default_factory=ChatData)


@router.post(
    "",
    response_model=ChatResponse,
    summary="Tanya chatbot",
    description=(
        "LLM mengenali pertanyaan. API membaca data terbaru dari PostgreSQL tanpa mengubah tugas. "
        "Tenggat hari ini mengikuti TASK_TIMEZONE (default Asia/Jakarta). Judul ambigu menghasilkan `clarification`, "
        "pertanyaan di luar cakupan menghasilkan `unsupported`."
    ),
    responses={
        200: docs.response("Jawaban dan data pendukung.", docs.ANSWER),
        422: docs.error(
            "validation_error",
            "Periksa kembali data yang dikirim.",
            message="Field required",
        ),
    },
)
def ask_chat(
    request: Request,
    user: Annotated[User, Depends(require_user)],
    payload: Annotated[
        ChatRequest,
        Body(
            openapi_examples={
                "selesai": {"summary": "Jumlah tugas selesai", "value": docs.QUESTION},
                "aktif": {
                    "summary": "Tugas belum selesai",
                    "value": {
                        "message": "Tampilkan semua task yang statusnya belum selesai."
                    },
                },
                "todo": {
                    "summary": "Belum dimulai",
                    "value": {"message": "Yang belum dikerjakan sama sekali apa?"},
                },
                "in_progress": {
                    "summary": "Sedang dikerjakan",
                    "value": {"message": "Yang sedang dikerjakan apa?"},
                },
                "hari_ini": {
                    "summary": "Tenggat hari ini",
                    "value": {"message": "Tugas apa saja yang deadlinenya hari ini?"},
                },
                "assignee": {
                    "summary": "Penanggung jawab",
                    "value": {
                        "message": "Siapa assignee dari task Audit halaman login?"
                    },
                },
            }
        ),
    ],
    session: DatabaseSession,
    classify: Annotated[Callable[[str], ChatIntent], Depends(get_classifier)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> ChatResponse:
    request.app.state.chat_limit.check(str(user.id))
    session.rollback()
    intent = classify(payload.message)

    if intent.operation == "unsupported":
        return ChatResponse(
            kind="unsupported",
            answer="Saya bisa mengecek tugas yang belum dimulai, sedang dikerjakan, atau belum selesai, jumlah tugas yang selesai, "
            "tenggat hari ini, atau penanggung jawab berdasarkan judul.",
        )

    if intent.operation == "done_count":
        count = session.scalar(
            select(func.count()).select_from(Task).where(Task.status == TaskStatus.DONE)
        )
        return ChatResponse(
            answer=f"Ada {count} tugas yang sudah selesai.",
            data=ChatData(count=count),
        )

    tasks = (
        select(Task).options(joinedload(Task.assignee)).order_by(Task.deadline, Task.id)
    )
    status_filters = {
        "todo": ((TaskStatus.TODO,), "belum dimulai"),
        "in_progress": ((TaskStatus.IN_PROGRESS,), "sedang dikerjakan"),
        "unfinished": ((TaskStatus.TODO, TaskStatus.IN_PROGRESS), "belum selesai"),
    }
    if intent.operation in status_filters:
        statuses, label = status_filters[intent.operation]
        rows = session.scalars(tasks.where(Task.status.in_(statuses))).all()
        answer = (
            f"Ada {len(rows)} tugas yang {label}."
            if rows
            else f"Tidak ada tugas yang {label}."
        )
        return ChatResponse(answer=answer, data=ChatData.from_tasks(rows))

    if intent.operation == "due_today":
        today = datetime.now(ZoneInfo(settings.task_timezone)).date()
        rows = session.scalars(tasks.where(Task.deadline == today)).all()
        answer = (
            f"Ada {len(rows)} tugas yang bertenggat hari ini."
            if rows
            else "Tidak ada tugas yang bertenggat hari ini."
        )
        return ChatResponse(answer=answer, data=ChatData.from_tasks(rows))

    if intent.title is None:
        return ChatResponse(
            kind="clarification", answer="Tugas mana yang ingin kamu tanyakan?"
        )

    rows = session.scalars(
        tasks.where(func.lower(Task.title) == func.lower(intent.title))
    ).all()
    data = ChatData.from_tasks(rows)
    if not rows:
        return ChatResponse(
            answer=f'Tidak ada tugas berjudul "{intent.title}".', data=data
        )
    if len(rows) > 1:
        return ChatResponse(
            kind="clarification",
            answer="Ada beberapa tugas dengan judul itu. Berikut tenggat dan penanggung jawabnya.",
            data=data,
        )

    task = rows[0]
    return ChatResponse(
        answer=f'Penanggung jawab tugas "{task.title}" adalah {task.assignee.display_name}.',
        data=data,
    )
