from argparse import ArgumentParser
from datetime import datetime, timedelta
from uuid import NAMESPACE_URL, uuid5
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.auth import password_hash
from app.config import get_settings
from app.db.models import Task, TaskStatus, User
from app.db.session import get_engine

DEMO_USERS = {"demo": "Rani Putri", "bima": "Bima Pratama", "sinta": "Sinta Dewi"}

DEMO_TASKS = (
    (
        "Audit halaman login",
        "Periksa validasi dan pesan gagal masuk.",
        TaskStatus.TODO,
        0,
        "demo",
    ),
    (
        "Perbarui dokumentasi API",
        "Tambahkan contoh respons untuk setiap endpoint.",
        TaskStatus.IN_PROGRESS,
        0,
        "sinta",
    ),
    (
        "Susun desain dashboard",
        "Tentukan tampilan desktop dan layar kecil.",
        TaskStatus.DONE,
        -1,
        "bima",
    ),
    (
        "Uji alur CRUD",
        "Verifikasi tambah, ubah status, dan hapus tugas.",
        TaskStatus.IN_PROGRESS,
        2,
        "bima",
    ),
    (
        "Rapikan data demo",
        "Siapkan akun dan tugas yang mudah dicoba reviewer.",
        TaskStatus.DONE,
        -2,
        "demo",
    ),
    (
        "Cek tampilan mobile",
        "Uji form tugas dan navigasi dengan lebar layar kecil.",
        TaskStatus.TODO,
        4,
        "sinta",
    ),
)


def seed_demo_data(session: Session) -> None:
    settings = get_settings()
    today = datetime.now(ZoneInfo(settings.task_timezone)).date()
    hashed_password = password_hash.hash(settings.demo_password.get_secret_value())
    users = [
        {
            "id": uuid5(NAMESPACE_URL, f"task-management/demo-user/{username}"),
            "username": username,
            "display_name": name,
            "password_hash": hashed_password,
        }
        for username, name in DEMO_USERS.items()
    ]
    session.execute(
        insert(User).values(users).on_conflict_do_nothing(index_elements=["username"])
    )
    assignees = {
        user.username: user.id
        for user in session.scalars(select(User).where(User.username.in_(DEMO_USERS)))
    }
    tasks = [
        {
            "id": uuid5(NAMESPACE_URL, f"task-management/demo-task/{title}"),
            "title": title,
            "description": description,
            "status": status,
            "deadline": today + timedelta(days=day_offset),
            "assignee_id": assignees[username],
        }
        for title, description, status, day_offset, username in DEMO_TASKS
    ]
    session.execute(
        insert(Task).values(tasks).on_conflict_do_nothing(index_elements=["id"])
    )
    session.commit()


if __name__ == "__main__":
    parser = ArgumentParser()
    parser.add_argument(
        "--if-empty", action="store_true", help="Skip existing accounts"
    )
    args = parser.parse_args()
    with Session(get_engine()) as session:
        if not args.if_empty or session.scalar(select(User.id).limit(1)) is None:
            seed_demo_data(session)
