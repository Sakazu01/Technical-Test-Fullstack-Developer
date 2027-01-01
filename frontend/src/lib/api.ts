type ApiOptions = RequestInit & { authenticated?: boolean };

const apiBase = (process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8000").replace(/\/$/, "");
const tokenKey = "task-management.access-token";

export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
    readonly fields?: Record<string, string>,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

export function readToken() {
  return window.sessionStorage.getItem(tokenKey);
}

export function saveToken(token: string) {
  window.sessionStorage.setItem(tokenKey, token);
}

export function clearToken() {
  window.sessionStorage.removeItem(tokenKey);
}

export function getErrorMessage(error: unknown) {
  if (error instanceof ApiError) return error.message;
  if (error instanceof SyntaxError) return "Respons server tidak dapat dibaca. Muat ulang halaman.";
  if (error instanceof DOMException && error.name === "TimeoutError") {
    return "Server terlalu lama merespons. Periksa hasilnya sebelum mencoba lagi.";
  }
  return "Tidak dapat menghubungi server. Periksa koneksi Anda dan coba lagi.";
}

export async function apiRequest<T>(path: string, options: ApiOptions = {}): Promise<T> {
  const { authenticated = true, ...request } = options;
  const headers = new Headers(request.headers);
  if (request.body) headers.set("Content-Type", "application/json");
  if (authenticated) {
    const token = readToken();
    if (token) headers.set("Authorization", `Bearer ${token}`);
  }

  const timeout = AbortSignal.timeout(path === "/chat" ? 130_000 : 30_000);
  const signal = request.signal ? AbortSignal.any([request.signal, timeout]) : timeout;
  const response = await fetch(`${apiBase}/api/v1${path}`, { ...request, headers, signal, cache: "no-store" });
  if (!response.ok) {
    if (response.status === 401 && authenticated) {
      clearToken();
      window.location.replace("/login?expired=1");
      throw new ApiError(401, "Sesi berakhir. Silakan masuk kembali.");
    }
    if (response.status === 429) {
      const seconds = Number(response.headers.get("Retry-After"));
      const wait = seconds > 0 ? `Coba lagi dalam ${seconds} detik.` : "Coba lagi sebentar.";
      throw new ApiError(429, `Terlalu banyak permintaan. ${wait}`);
    }
    const body: { error?: { message?: string; fields?: Record<string, string> } } =
      await response.json().catch(() => ({}));
    if (response.status >= 500 && !(path === "/chat" && response.status === 503)) {
      throw new ApiError(response.status, "Server sedang bermasalah. Coba lagi sebentar.");
    }
    const message = body?.error?.message;
    const fallback = response.status === 403
      ? "Anda tidak memiliki akses untuk tindakan ini."
      : "Permintaan gagal. Periksa data dan coba lagi.";
    throw new ApiError(response.status, typeof message === "string" && message.trim() ? message : fallback, body?.error?.fields);
  }

  return (response.status === 204 ? undefined : await response.json()) as T;
}
