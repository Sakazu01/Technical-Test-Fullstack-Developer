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
| Chatbot | OpenAI Python SDK dan provider yang kompatibel dengan OpenAI Chat Completions |

## Arsitektur

![Arsitektur Task Management dari Next.js ke FastAPI, PostgreSQL, dan provider LLM](docs/architecture/system-overview.png)

Next.js menyediakan antarmuka aplikasi. FastAPI menyediakan login, daftar pengguna, CRUD tugas, pencarian, dan filter dengan autentikasi JWT. SQLAlchemy menghubungkan API ke PostgreSQL. Setiap tugas memiliki satu penanggung jawab melalui `tasks.assignee_id → users.id`.

Chatbot mengirim pertanyaan ke provider LLM untuk mengenali jenis pertanyaan dan judul tugas. FastAPI memvalidasi respons model, menjalankan query baca di PostgreSQL, lalu menyusun jawaban dari hasil query. Histori percakapan tidak disimpan di database.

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

### Menjalankan chatbot

Chatbot memakai SDK `openai` dengan output terstruktur. Contoh konfigurasi untuk Ollama lokal dengan model `qwen3.5:9b` yang sudah terpasang:

```dotenv
LLM_BASE_URL=http://127.0.0.1:11434/v1
LLM_MODEL=qwen3.5:9b
LLM_REASONING_EFFORT=none
LLM_TIMEOUT_SECONDS=90
```

Masukkan pengaturan tersebut ke `.env` di root, nyalakan Ollama, lalu jalankan ulang FastAPI. Untuk provider cloud, isi `LLM_MODEL` dan `LLM_API_KEY` dengan kredensial provider. Gunakan `LLM_BASE_URL` beralamat HTTPS untuk endpoint kompatibel selain endpoint default OpenAI. Model harus mendukung respons JSON terstruktur. Jika provider belum dikonfigurasi, fitur tugas tetap bisa digunakan.

Buka **Chatbot** dari dashboard dan coba:

- Tampilkan semua tugas yang belum selesai.
- Berapa jumlah tugas yang sudah selesai?
- Tugas apa saja yang tenggatnya hari ini?
- Siapa assignee dari tugas Audit halaman login?

Tenggat hari ini memakai zona waktu `TASK_TIMEZONE`, dengan default `Asia/Jakarta`.
