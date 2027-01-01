from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select

from app import api_docs as docs
from app.auth import require_user
from app.db.models import User
from app.db.session import DatabaseSession

router = APIRouter(
    prefix="/users",
    tags=["Users"],
    dependencies=[Depends(require_user)],
    responses={401: docs.UNAUTHORIZED},
)


class UserSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    display_name: str


@router.get(
    "",
    response_model=list[UserSummary],
    summary="Daftar assignee",
    description="GET /api/v1/users tanpa parameter. Pilih ID pengguna dari daftar yang diurutkan menurut nama untuk mengisi `assignee_id`.",
    responses={200: docs.response("ID dan nama pengguna.", [docs.ASSIGNEE])},
)
def list_users(session: DatabaseSession):
    return session.scalars(select(User).order_by(User.display_name, User.id)).all()
