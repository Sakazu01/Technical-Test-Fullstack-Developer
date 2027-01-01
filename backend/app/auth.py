from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal
from uuid import UUID

import jwt
from fastapi import APIRouter, Body, Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pwdlib import PasswordHash
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select

from app import api_docs as docs
from app.config import Settings, get_settings
from app.db.models import User
from app.db.session import DatabaseSession
from app.errors import ApiError

router = APIRouter(prefix="/auth", tags=["Auth"])
bearer = HTTPBearer(auto_error=False)
password_hash = PasswordHash.recommended()
dummy_hash = password_hash.hash("not-an-account")
SIGNING_ALGORITHM = "HS256"
TOKEN_ISSUER = "task-management"


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: str = Field(min_length=1, max_length=80, pattern=r"^[^\x00]+$")
    password: str = Field(min_length=1, max_length=256)


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int


def unauthorized() -> ApiError:
    return ApiError(
        401,
        "unauthorized",
        "Sesi tidak valid atau sudah berakhir. Silakan masuk kembali.",
        headers={"WWW-Authenticate": "Bearer"},
    )


@router.post(
    "/login",
    summary="Login",
    description="Masukkan kredensial akun yang sudah terdaftar. Contoh memakai akun demo awal. Masa berlaku token dinyatakan dalam detik (`expires_in`).",
    responses={
        200: docs.response("Token JWT untuk akses API.", docs.TOKEN),
        401: docs.error("invalid_credentials", "Nama pengguna atau kata sandi salah."),
        429: docs.RATE_LIMITED,
        422: docs.error(
            "validation_error",
            "Periksa kembali data yang dikirim.",
            password="Field required",
        ),
    },
)
def login(
    request: Request,
    payload: Annotated[
        LoginRequest, Body(openapi_examples={"demo": {"value": docs.LOGIN}})
    ],
    session: DatabaseSession,
    settings: Annotated[Settings, Depends(get_settings)],
) -> TokenResponse:
    request.app.state.login_limit.check(
        request.client.host if request.client else "unknown"
    )
    account = session.scalar(
        select(User).where(User.username == payload.username.strip())
    )
    stored_hash = account.password_hash if account else dummy_hash
    valid_password = password_hash.verify(payload.password, stored_hash)
    if account is None or not valid_password:
        raise ApiError(
            401, "invalid_credentials", "Nama pengguna atau kata sandi salah."
        )

    issued_at = datetime.now(UTC)
    lifetime = timedelta(minutes=settings.access_token_minutes)
    claims = {
        "sub": str(account.id),
        "iss": TOKEN_ISSUER,
        "iat": issued_at,
        "exp": issued_at + lifetime,
    }
    token = jwt.encode(
        claims, settings.jwt_secret.get_secret_value(), algorithm=SIGNING_ALGORITHM
    )
    return TokenResponse(access_token=token, expires_in=int(lifetime.total_seconds()))


def require_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    session: DatabaseSession,
    settings: Annotated[Settings, Depends(get_settings)],
) -> User:
    if credentials is None:
        raise unauthorized()
    try:
        claims = jwt.decode(
            credentials.credentials,
            settings.jwt_secret.get_secret_value(),
            algorithms=[SIGNING_ALGORITHM],
            issuer=TOKEN_ISSUER,
            options={"require": ["sub", "iss", "iat", "exp"]},
        )
        user_id = UUID(claims["sub"])
    except (jwt.InvalidTokenError, TypeError, ValueError) as exc:
        raise unauthorized() from exc

    user = session.get(User, user_id)
    if user is None:
        raise unauthorized()
    return user
