"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";

import { Brand } from "@/components/brand";
import { apiRequest, getErrorMessage, readToken, saveToken } from "@/lib/api";

export function LoginForm({ expired }: { expired: boolean }) {
  const router = useRouter();
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (readToken()) router.replace("/tasks");
  }, [router]);

  async function handleLogin(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pending) return;

    const form = new FormData(event.currentTarget);
    const username = String(form.get("username") ?? "").trim();
    const password = String(form.get("password") ?? "");
    if (!username || !password) {
      setError(!username ? "Masukkan nama pengguna." : "Masukkan kata sandi.");
      return;
    }
    setPending(true);
    setError("");
    try {
      const token = await apiRequest<{ access_token: string }>("/auth/login", {
        authenticated: false,
        method: "POST",
        body: JSON.stringify({ username, password }),
      });
      saveToken(token.access_token);
      router.replace("/tasks");
    } catch (requestError) {
      setError(getErrorMessage(requestError));
      setPending(false);
    }
  }

  return (
    <main className="login-layout">
      <section className="login-card" aria-labelledby="login-title">
        <Brand />
        <h1 id="login-title">Masuk</h1>
        <p className="muted">Masuk untuk membuka daftar tugas.</p>
        <form noValidate onSubmit={handleLogin} className="form-stack">
          {expired && !error && <p className="notice" role="alert">Sesi berakhir. Masuk kembali untuk melanjutkan.</p>}
          {error && <p className="form-error" role="alert">{error}</p>}
          <label className="field">
            Nama pengguna
            <input name="username" autoComplete="username" required maxLength={80} />
          </label>
          <label className="field">
            Kata sandi
            <input name="password" type="password" autoComplete="current-password" required maxLength={256} />
          </label>
          <button className="button button-primary" type="submit" disabled={pending}>
            {pending ? "Sedang masuk…" : "Masuk"}
          </button>
        </form>
      </section>
    </main>
  );
}
