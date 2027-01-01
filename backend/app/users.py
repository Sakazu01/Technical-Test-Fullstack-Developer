from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select

from app.auth import require_user
from app.db.models import User
from app.db.session import DatabaseSession
from app.errors import ErrorResponse

router = APIRouter(
    prefix="/users",
    tags=["Users"],
    dependencies=[Depends(require_user)],
    responses={401: {"model": ErrorResponse}},
)


class UserSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    display_name: str


@router.get("", response_model=list[UserSummary])
def list_users(session: DatabaseSession):
    return session.scalars(select(User).order_by(User.display_name, User.id)).all()
