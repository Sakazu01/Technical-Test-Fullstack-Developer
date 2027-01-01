"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useState } from "react";

import { Brand } from "@/components/brand";
import { Icon } from "@/components/icon";
import { Modal } from "@/components/modal";
import { apiRequest, clearToken, getErrorMessage, readToken } from "@/lib/api";
import { TaskForm } from "./task-form";
import { TaskList } from "./task-list";
import type { Assignee, Task, TaskInput, TaskPage, TaskStatus } from "./types";

type LoadResult =
  | { key: string; data: TaskPage; assignees: Assignee[] }
  | { key: string; error: string };
type TaskDialog = { kind: "create" } | { kind: "edit" | "delete"; task: Task };

export function TaskDashboard() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const requestedPage = Number(searchParams.get("page") ?? "1");
  const page = Number.isSafeInteger(requestedPage) && requestedPage > 0
    ? Math.min(requestedPage, 1_000_000)
    : 1;
  const [revision, setRevision] = useState(0);
  const [result, setResult] = useState<LoadResult>();
  const [dialog, setDialog] = useState<TaskDialog>();
  const [notice, setNotice] = useState("");
  const [actionError, setActionError] = useState("");
  const [updating, setUpdating] = useState<string | null>(null);
  const [deleting, setDeleting] = useState(false);
  const loadKey = `${page}:${revision}`;
  const loaded = result?.key === loadKey ? result : undefined;
  const current = loaded && "data" in loaded ? loaded : undefined;

  useEffect(() => {
    if (!readToken()) {
      router.replace("/login");
      return;
    }

    const controller = new AbortController();
    Promise.all([
      apiRequest<TaskPage>(`/tasks?page=${page}`, { signal: controller.signal }),
      apiRequest<Assignee[]>("/users", { signal: controller.signal }),
    ])
      .then(([data, assignees]) => {
        if (controller.signal.aborted) return;
        const lastPage = Math.max(1, Math.ceil(data.total / data.page_size));
        if (page > lastPage) {
          router.replace(lastPage === 1 ? "/tasks" : `/tasks?page=${lastPage}`);
          return;
        }
        setResult({ key: loadKey, data, assignees });
      })
      .catch((error: unknown) => {
        if (!controller.signal.aborted) setResult({ key: loadKey, error: getErrorMessage(error) });
      });

    return () => controller.abort();
  }, [loadKey, page, router]);

  function refresh(message?: string) {
    setRevision((currentRevision) => currentRevision + 1);
    if (message) setNotice(message);
  }

  function beginAction(next: TaskDialog) {
    setNotice("");
    setActionError("");
    setDialog(next);
  }

  async function saveTask(input: TaskInput) {
    const editedTask = dialog?.kind === "edit" ? dialog.task : undefined;
    await apiRequest<Task>(editedTask ? `/tasks/${editedTask.id}` : "/tasks", {
      method: editedTask ? "PATCH" : "POST",
      body: JSON.stringify(input),
    });
    setDialog(undefined);
    refresh(editedTask ? "Tugas berhasil diperbarui." : "Tugas berhasil ditambahkan.");
  }

  async function updateStatus(task: Task, status: TaskStatus) {
    if (updating || task.status === status) return;
    setNotice("");
    setActionError("");
    setUpdating(task.id);
    try {
      await apiRequest<Task>(`/tasks/${task.id}`, {
        method: "PATCH",
        body: JSON.stringify({ status }),
      });
      refresh("Status tugas berhasil diperbarui.");
    } catch (error) {
      setActionError(getErrorMessage(error));
    } finally {
      setUpdating(null);
    }
  }

  async function deleteTask(task: Task) {
    if (deleting) return;
    setDeleting(true);
    setActionError("");
    try {
      await apiRequest<void>(`/tasks/${task.id}`, { method: "DELETE" });
      setDialog(undefined);
      refresh("Tugas berhasil dihapus.");
    } catch (error) {
      setActionError(getErrorMessage(error));
    } finally {
      setDeleting(false);
    }
  }

  const totalPages = current ? Math.max(1, Math.ceil(current.data.total / current.data.page_size)) : 1;

  return (
    <>
      <header className="app-header">
        <div className="app-shell header-content">
          <Brand />
          <button className="button button-secondary" onClick={() => {
            clearToken();
            router.replace("/login");
          }}>
            <Icon name="logout" width={17} height={17} /> Keluar
          </button>
        </div>
      </header>

      <main className="app-shell tasks-main">
        <div className="page-heading">
          <div>
            <h1>Daftar tugas</h1>
            {current && <p className="muted">{current.data.total} tugas</p>}
          </div>
          <button className="button button-primary" disabled={!current?.assignees.length} onClick={() => beginAction({ kind: "create" })}>
            <Icon name="plus" width={18} height={18} /> Tambah tugas
          </button>
        </div>

        {notice && <p className="notice success" role="status">{notice}</p>}
        {actionError && dialog?.kind !== "delete" && <p className="form-error" role="alert">{actionError}</p>}
        <section className="task-panel" aria-label="Daftar tugas" aria-busy={!loaded}>
          {!loaded && <p className="page-message" role="status">Memuat daftar tugas…</p>}
          {loaded && "error" in loaded && (
            <div className="page-message" role="alert">
              <p>{loaded.error}</p>
              <button className="button button-secondary mt-3" onClick={() => refresh()}>Coba lagi</button>
            </div>
          )}
          {current && (
            <>
              {current.data.items.length ? (
                <TaskList
                  tasks={current.data.items}
                  updating={updating}
                  onEdit={(task) => beginAction({ kind: "edit", task })}
                  onDelete={(task) => beginAction({ kind: "delete", task })}
                  onStatusChange={updateStatus}
                />
              ) : <p className="page-message">Belum ada tugas.</p>}
              {totalPages > 1 && (
                <nav className="pagination" aria-label="Halaman tugas">
                  <span>Halaman {page} dari {totalPages}</span>
                  <div className="flex items-center gap-2">
                    <button className="icon-button" aria-label="Halaman sebelumnya" disabled={page <= 1} onClick={() => router.replace(page === 2 ? "/tasks" : `/tasks?page=${page - 1}`)}>
                      <Icon name="chevronLeft" width={17} height={17} />
                    </button>
                    <button className="icon-button" aria-label="Halaman berikutnya" disabled={page >= totalPages} onClick={() => router.replace(`/tasks?page=${page + 1}`)}>
                      <Icon name="chevronRight" width={17} height={17} />
                    </button>
                  </div>
                </nav>
              )}
            </>
          )}
        </section>
      </main>

      {dialog && dialog.kind !== "delete" && current && (
        <TaskForm
          task={dialog.kind === "edit" ? dialog.task : undefined}
          assignees={current.assignees}
          onSave={saveTask}
          onClose={() => setDialog(undefined)}
        />
      )}
      {dialog?.kind === "delete" && (
        <Modal title="Hapus tugas" busy={deleting} onClose={() => setDialog(undefined)}>
          <p className="muted">Hapus tugas <strong>{dialog.task.title}</strong>?</p>
          {actionError && <p className="form-error mt-3" role="alert">{actionError}</p>}
          <div className="dialog-actions mt-6">
            <button className="button button-secondary" onClick={() => setDialog(undefined)} disabled={deleting}>Batal</button>
            <button className="button button-danger" onClick={() => deleteTask(dialog.task)} disabled={deleting}>
              {deleting ? "Menghapus…" : "Hapus tugas"}
            </button>
          </div>
        </Modal>
      )}
    </>
  );
}
