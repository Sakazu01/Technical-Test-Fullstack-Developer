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
| Bonus chatbot | Provider LLM yang dipanggil dari FastAPI |

## Arsitektur

![Arsitektur Task Management dari Next.js ke FastAPI, PostgreSQL, dan provider LLM](docs/architecture/system-overview.png)

Next.js menangani antarmuka login dan daftar tugas. FastAPI memvalidasi akses dan menggunakan SQLAlchemy untuk membaca atau menulis PostgreSQL. Chatbot memakai provider LLM untuk memahami pertanyaan, lalu backend menyusun jawaban dari hasil query pada data tugas.

- [Sumber diagram Draw.io](docs/architecture/system-overview.drawio)
- [Rancangan ERD dalam format DBML](docs/erd/schema.dbml)

## Cara menjalankan

Untuk menjalankan frontend, pastikan Node.js dan npm sudah terpasang. Dari root repository, jalankan:

```bash
cd frontend
npm ci
npm run dev
```

Buka [localhost:3000](http://localhost:3000).
