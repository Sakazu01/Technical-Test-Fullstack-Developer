from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app import auth, tasks, users
from app.chat import routes as chat
from app.config import get_settings
from app.errors import install_error_handlers
from app.security import RequestLimit


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="Task Management API",
        description=(
            "Jalankan **Login** melalui **Try it out** dan **Execute**. Salin nilai "
            "`access_token` ke **Authorize** tanpa awalan `Bearer`. "
            "Ambil `assignee_id` dari daftar pengguna dan `task_id` dari daftar tugas atau respons pembuatan tugas. "
            "ID dan token di contoh respons hanya ilustrasi."
        ),
    )
    app.state.login_limit = RequestLimit(per_minute=10)
    app.state.chat_limit = RequestLimit(per_minute=20)

    @app.middleware("http")
    async def secure_responses(request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
        expose_headers=["Retry-After"],
    )
    install_error_handlers(app)

    for router in (auth.router, users.router, tasks.router, chat.router):
        app.include_router(router, prefix="/api/v1")
    return app


app = create_app()
