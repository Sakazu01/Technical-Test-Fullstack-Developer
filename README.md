# Task Management

Aplikasi manajemen tugas untuk technical test Fullstack Developer PT Moonlay Technologies, dengan pengelolaan tugas, penanggung jawab, status, dan tenggat.

## Tech stack

| Bagian | Teknologi |
| --- | --- |
| Frontend | Next.js App Router, React, TypeScript, Tailwind CSS |
| Backend | Python, FastAPI, REST API, autentikasi JWT |
| Database | PostgreSQL, SQLAlchemy, Alembic |
| Pengembangan | npm, uv, Docker Compose, ESLint |
| Dokumentasi API | OpenAPI dan Postman Collection |

## Arsitektur

![Arsitektur Task Management dari Next.js ke FastAPI, PostgreSQL, dan provider LLM](docs/architecture/system-overview.png)

Next.js menyediakan antarmuka aplikasi. FastAPI menyediakan login, daftar pengguna, dan CRUD tugas dengan autentikasi JWT. SQLAlchemy menghubungkan API ke PostgreSQL. Setiap tugas memiliki satu penanggung jawab melalui `tasks.assignee_id → users.id`.

- [Sumber diagram Draw.io](docs/architecture/system-overview.drawio)
- [ERD PostgreSQL](docs/erd/task-management-erd.png) dan [sumber DBML](docs/erd/schema.dbml)
- [Postman Collection](docs/postman/task-management.postman_collection.json)

## Cara menjalankan

Siapkan Node.js 24, npm, uv, serta Docker dengan Docker Compose. uv memakai Python 3.14 untuk backend.

Dari root repository, salin `.env.example` ke `.env` jika belum ada. Pasang dependensi Python dan buat kunci JWT lokal:

```bash
cp .env.example .env
cd backend
uv sync --locked
uv run --locked python -c "import secrets; print(secrets.token_urlsafe(32))"
```

Isi `JWT_SECRET` di file `.env` root dengan hasil perintah terakhir. Lalu dari root repository jalankan PostgreSQL dan API:

```bash
docker compose up -d --wait postgres
cd backend
uv run --locked alembic upgrade head
uv run --locked python -m app.seed
uv run --locked uvicorn app.main:app --reload
```

Di terminal lain, jalankan frontend dari root repository:

```bash
cd frontend
npm ci
npm run dev
```

Buka [frontend](http://localhost:3000), [Swagger UI](http://127.0.0.1:8000/docs), atau [OpenAPI JSON](http://127.0.0.1:8000/openapi.json).

Masuk ke frontend dengan akun demo `demo` dan kata sandi `TaskDemo123!`. Jika port API berbeda, atur `NEXT_PUBLIC_API_BASE_URL` di `frontend/.env.local` lalu jalankan ulang frontend.

Untuk mencoba API, impor Postman Collection dan jalankan request sesuai urutan, mulai dari **Login**. Collection menyimpan token, ID assignee, dan ID task dari respons.
