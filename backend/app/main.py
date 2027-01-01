from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import auth, tasks, users
from app.chat import routes as chat
from app.config import get_settings
from app.errors import install_error_handlers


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
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
    )
    install_error_handlers(app)

    for router in (auth.router, users.router, tasks.router, chat.router):
        app.include_router(router, prefix="/api/v1")
    return app


app = create_app()
