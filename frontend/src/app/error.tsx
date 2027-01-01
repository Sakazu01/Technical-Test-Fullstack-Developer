"use client";

export default function ErrorPage({ retry }: { retry: () => void }) {
  return (
    <main className="app-shell tasks-main">
      <h1>Halaman tidak dapat ditampilkan</h1>
      <p className="form-error" role="alert">Terjadi kesalahan saat memuat halaman. Silakan coba lagi.</p>
      <button className="button button-primary" onClick={retry}>Coba lagi</button>
    </main>
  );
}
