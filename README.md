# Task Management

Aplikasi manajemen tugas untuk technical test Fullstack Developer PT Moonlay Technologies, dengan pengelolaan tugas, penanggung jawab, status, dan tenggat.

![Dashboard dengan pencarian, filter, status, tenggat, dan penanggung jawab](docs/screenshots/dashboard.png)

<details>
<summary>Lihat halaman login, formulir tugas, dan chatbot</summary>

![Login akun demo](docs/screenshots/login.png)

![Mengedit tugas dan memilih penanggung jawab](docs/screenshots/edit-task.png)

![Chatbot menampilkan tugas yang belum selesai](docs/screenshots/chatbot.png)

</details>

## Tech stack

| Bagian | Teknologi |
| --- | --- |
| Frontend | Next.js App Router, React, TypeScript, Tailwind CSS |
| Backend | Python, FastAPI, REST API, autentikasi JWT |
| Database | PostgreSQL, SQLAlchemy, Alembic |
| Pengembangan | npm, uv, Docker Compose, ESLint |
| Dokumentasi API | OpenAPI dan Postman Collection |
| Chatbot | Google Gemini 3.1 Flash-Lite melalui SDK Python `openai` |

## Arsitektur

![Arsitektur Task Management dari Next.js ke FastAPI, PostgreSQL, dan provider LLM](docs/architecture/system-overview.png)

Next.js menyediakan antarmuka aplikasi. FastAPI menyediakan login, daftar pengguna, CRUD tugas, pencarian, dan filter dengan autentikasi JWT. SQLAlchemy menghubungkan API ke PostgreSQL. Setiap tugas memiliki satu penanggung jawab melalui `tasks.assignee_id → users.id`.

Chatbot mengirim pertanyaan ke provider LLM untuk mengenali jenis pertanyaan dan judul tugas. FastAPI memvalidasi respons model, menjalankan query baca di PostgreSQL, lalu menyusun jawaban dari hasil query. Histori percakapan tidak disimpan di database.

- [Sumber diagram Draw.io](docs/architecture/system-overview.drawio)
- [ERD PostgreSQL](docs/erd/task-management-erd.png) dan [sumber DBML](docs/erd/schema.dbml)
- [Postman Collection](docs/postman/task-management.postman_collection.json)

## Cara menjalankan

### Docker Compose

Jalankan Docker Desktop atau Docker Engine dengan Compose v2 atau lebih baru. Jalankan perintah dari direktori utama proyek.

1. Jika belum ada `.env`, salin `.env.example` ke `.env` dengan `cp .env.example .env`. Pertahankan file lama jika sudah ada.
2. Isi `JWT_SECRET` dengan kunci acak minimal 32 karakter. Untuk membuatnya tanpa memasang Python, jalankan `docker run --rm python:3.14-slim python -c "import secrets; print(secrets.token_urlsafe(32))"`. Simpan kunci hanya di `.env`.
3. Pastikan port `3000` dan `8000` tersedia. Jika PostgreSQL lokal memakai port `5432`, pilih port kosong seperti `POSTGRES_PORT=5433`. Antar-container, FastAPI tetap memakai `postgres:5432`.
4. Jalankan seluruh layanan dan tunggu hingga siap.

```bash
docker compose up -d --build --wait
docker compose ps
```

Buka [aplikasi](http://localhost:3000) dan masuk dengan `demo` / `TaskDemo123!`. Lihat [Swagger UI](http://127.0.0.1:8000/docs) untuk mencoba API. Konfigurasi chatbot ada [di bawah](#menjalankan-chatbot).

Backend menjalankan migrasi saat mulai. Jika tabel pengguna kosong, backend menambahkan tiga akun dan enam tugas contoh. Data tersimpan di volume PostgreSQL. Gunakan `docker compose logs --tail=100 backend` untuk melihat log dan `docker compose down` untuk menghentikan layanan tanpa menghapus data.

<details>
<summary>Alternatif pengembangan lokal dengan Node.js dan Python</summary>

Siapkan Node.js 24, npm, uv, serta Docker dengan Docker Compose. uv memakai Python 3.14 untuk backend. Hentikan frontend dan backend Docker terlebih dahulu jika keduanya masih berjalan.

Dari root repository, salin `.env.example` ke `.env` jika belum ada. Pasang dependensi Python dan buat kunci JWT lokal:

```bash
cp .env.example .env
cd backend
uv sync --locked
uv run --locked python -c "import secrets; print(secrets.token_urlsafe(32))"
```

Isi `JWT_SECRET` di `.env` root dengan hasil perintah terakhir. Simpan semua kunci di file lokal ini. Jika port `5432` sudah digunakan, ubah `POSTGRES_PORT` menjadi `5433` dan ganti `:5432/` dengan `:5433/` di `DATABASE_URL`. Nama database, pengguna, dan kata sandi di URL harus sesuai dengan pengaturan PostgreSQL. Docker memakai nilai awal tersebut saat membuat volume baru.

Jalankan PostgreSQL dan API dari root repository:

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

Jika port API berbeda, atur `NEXT_PUBLIC_API_BASE_URL` di `frontend/.env.local` dan `base_url` di Postman, lalu jalankan ulang frontend.

</details>

Jika Anda mengubah `DEMO_PASSWORD` sebelum seeding pertama, gunakan nilai tersebut untuk login dan variabel `password` di Postman. Menjalankan seed ulang tidak mengganti kata sandi akun yang sudah ada.

Untuk mencoba API, impor Postman Collection dan jalankan request sesuai urutan, mulai dari **Login**. Collection menyimpan token, ID assignee, dan ID task dari respons.

Konfigurasi ini ditujukan untuk demo lokal. Semua akun berbagi daftar tugas dan dapat mengubahnya. Setiap proses API membatasi login hingga 10 permintaan per menit per alamat IP dan chatbot hingga 20 pertanyaan per menit per akun. Jika menerima HTTP 429, tunggu sesuai jumlah detik pada header `Retry-After`.

### Menjalankan chatbot

Chatbot bersifat opsional. Login dan pengelolaan tugas tetap berfungsi tanpa konfigurasi AI.

1. Pilih layanan atau server lokal yang kompatibel dengan OpenAI Chat Completions. Pilih model yang mendukung respons JSON terstruktur (`json_schema`). Backend menggunakan SDK Python `openai` untuk berkomunikasi dengan layanan tersebut.
2. Buka file `.env` di direktori utama proyek. Isi tiga variabel berikut sesuai dokumentasi layanan yang dipilih.

   | Variabel | Nilai yang diisi |
   | --- | --- |
   | `LLM_BASE_URL` | URL dasar API yang kompatibel, tanpa akhiran `/chat/completions`. Gunakan HTTPS untuk layanan cloud. |
   | `LLM_MODEL` | ID model yang tersedia di akun atau server lokal Anda. |
   | `LLM_API_KEY` | Kunci API dari layanan yang dipilih. Biarkan kosong jika server lokal tidak memerlukan autentikasi. |

3. Terapkan perubahan dengan `docker compose up -d --wait backend` atau jalankan ulang FastAPI jika memakai instalasi manual. Untuk model lokal, pastikan server model dapat diakses dari backend. Di dalam container, `localhost` merujuk ke container itu sendiri.
4. Masuk dan pilih **Chatbot** di bilah atas. Di desktop, panel kanan bisa diperlebar sambil melihat daftar tugas. Di layar kecil, panel memenuhi layar. Pilih ikon chat pada baris tugas untuk menyiapkan pertanyaan tentang penanggung jawabnya. Periksa draf, lalu tekan **Kirim**.

<details>
<summary>Contoh konfigurasi yang sudah diuji dengan Google Gemini</summary>

Buat kunci di [Google AI Studio](https://aistudio.google.com/apikey). Ganti `<kunci-api>` dengan kunci Anda di file `.env`.

```dotenv
LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/
LLM_MODEL=gemini-3.1-flash-lite
LLM_API_KEY=<kunci-api>
```

</details>

**Contoh pertanyaan**

- Tampilkan semua tugas yang belum selesai.
- Tugas apa yang belum dimulai? (Todo)
- Tugas apa yang sedang dikerjakan? (In Progress)
- Berapa jumlah tugas yang sudah selesai?
- Tugas apa saja yang tenggatnya hari ini?
- Siapa assignee dari tugas Audit halaman login?

Tenggat hari ini memakai zona waktu `TASK_TIMEZONE`, dengan default `Asia/Jakarta`.
