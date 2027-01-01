"""Contoh statis OpenAPI untuk akun demo dan satu siklus CRUD."""

from app.errors import ErrorResponse

LOGIN = {"username": "demo", "password": "TaskDemo123!"}
TOKEN = {
    "access_token": "example-access-token",
    "token_type": "bearer",
    "expires_in": 3600,
}
ASSIGNEE = {"id": "9fd48157-2ad2-5606-9583-90cf24eccd27", "display_name": "Rani Putri"}
NEW_TASK = {
    "title": "Periksa dokumentasi",
    "description": "Cocokkan contoh Postman dengan respons API.",
    "status": "todo",
    "deadline": "2030-07-15",
    "assignee_id": ASSIGNEE["id"],
}
TASK = {
    **NEW_TASK,
    "id": "7f10f2fc-b3f6-4d17-b967-76ca4d97d812",
    "assignee": ASSIGNEE,
    "created_at": "2030-07-12T02:00:00Z",
    "updated_at": "2030-07-12T02:00:00Z",
}
CHANGES = {"title": "Dokumentasi sudah diperiksa", "status": "done"}
UPDATED_TASK = {**TASK, **CHANGES, "updated_at": "2030-07-12T02:15:00Z"}
TASK_PAGE = {"items": [TASK], "total": 1, "page": 1, "page_size": 25}
EMPTY_PAGE = {**TASK_PAGE, "items": [], "total": 0}
QUESTION = {"message": "Berapa jumlah tugas yang sudah selesai?"}
ANSWER = {
    "kind": "answer",
    "answer": "Ada 2 tugas yang sudah selesai.",
    "data": {"count": 2, "tasks": []},
}


def response(description: str, example: dict | list) -> dict:
    return {
        "description": description,
        "content": {"application/json": {"example": example}},
    }


def error(code: str, description: str, **fields: str) -> dict:
    details = {"code": code, "message": description}
    if fields:
        details["fields"] = fields
    return {"model": ErrorResponse, **response(description, {"error": details})}


RATE_LIMITED = error("rate_limited", "Terlalu banyak permintaan. Coba lagi sebentar.")
UNAUTHORIZED = error(
    "unauthorized", "Sesi tidak valid atau sudah berakhir. Silakan masuk kembali."
)
NOT_FOUND = error("task_not_found", "Tugas tidak ditemukan.")
INVALID_ASSIGNEE = error(
    "validation_error",
    "Penanggung jawab tidak ditemukan.",
    assignee_id="Pilih pengguna yang tersedia.",
)
INVALID_ID = error(
    "validation_error",
    "Periksa kembali data yang dikirim.",
    task_id="Input should be a valid UUID, invalid length: found 1",
)
LIST_RESPONSE = {
    "description": "Total dihitung sebelum pembagian halaman.",
    "content": {
        "application/json": {
            "examples": {
                "semua": {"summary": "Daftar tugas", "value": TASK_PAGE},
                "filter": {"summary": "Filter tanpa hasil", "value": EMPTY_PAGE},
            }
        }
    },
}
