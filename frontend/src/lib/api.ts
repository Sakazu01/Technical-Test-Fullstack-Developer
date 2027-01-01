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
  return error instanceof ApiError ? error.message : "Server belum bisa dihubungi. Coba lagi.";
}

export async function apiRequest<T>(path: string, options: ApiOptions = {}): Promise<T> {
  const { authenticated = true, ...request } = options;
  const headers = new Headers(request.headers);
  if (request.body) headers.set("Content-Type", "application/json");
  if (authenticated) {
    const token = readToken();
    if (token) headers.set("Authorization", `Bearer ${token}`);
  }

  const response = await fetch(`${apiBase}/api/v1${path}`, { ...request, headers, cache: "no-store" });
  if (!response.ok) {
    if (response.status === 401 && authenticated) {
      clearToken();
      window.location.replace("/login?expired=1");
    }
    const body: { error?: { message?: string; fields?: Record<string, string> } } =
      await response.json().catch(() => ({}));
    throw new ApiError(response.status, body.error?.message ?? "Permintaan gagal.", body.error?.fields);
  }

  return (response.status === 204 ? undefined : await response.json()) as T;
}
