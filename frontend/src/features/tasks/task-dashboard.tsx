"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useMemo, useRef, useState } from "react";

import { Brand } from "@/components/brand";
import { ErrorAlert } from "@/components/error-alert";
import { Icon } from "@/components/icon";
import { Modal } from "@/components/modal";
import { ChatPanel } from "@/features/chat/chat-panel";
import { apiRequest, clearToken, getErrorMessage, readToken } from "@/lib/api";
import { TaskFilters, taskPath, type Filters } from "./task-filters";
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
  const filters: Filters = useMemo(() => ({
    q: searchParams.get("q") ?? "",
    status: searchParams.get("status") ?? "",
    assigneeId: searchParams.get("assignee_id") ?? "",
  }), [searchParams]);
  const [revision, setRevision] = useState(0);
  const [result, setResult] = useState<LoadResult>();
  const [dialog, setDialog] = useState<TaskDialog>();
  const [notice, setNotice] = useState("");
  const [actionError, setActionError] = useState("");
  const [updating, setUpdating] = useState<string | null>(null);
  const [deleting, setDeleting] = useState(false);
  const [chatVisible, setChatVisible] = useState(false);
  const [question, setQuestion] = useState("");
  const chatButton = useRef<HTMLButtonElement>(null);
  const chatInput = useRef<HTMLTextAreaElement>(null);

  function openChat(task?: Task) {
    if (task) setQuestion(`Siapa penanggung jawab tugas "${task.title}"?`);
    setChatVisible(true);
    requestAnimationFrame(() => chatInput.current?.focus());
  }

  function closeChat() {
    setChatVisible(false);
    requestAnimationFrame(() => chatButton.current?.focus({ preventScroll: true }));
  }

  useEffect(() => {
    if (!chatVisible || dialog) return;
    function handleEscape(event: KeyboardEvent) {
      if (event.key === "Escape" && !event.isComposing) closeChat();
    }
    document.addEventListener("keydown", handleEscape);
    return () => document.removeEventListener("keydown", handleEscape);
  }, [chatVisible, dialog]);
  const listPath = taskPath(page, filters);
  const loadKey = `${listPath}:${revision}`;
  const loaded = result?.key === loadKey ? result : undefined;
  const current = loaded && "data" in loaded ? loaded : undefined;
  const assignees = result && "data" in result ? result.assignees : [];
  const hasFilters = Boolean(filters.q || filters.status || filters.assigneeId);

  useEffect(() => {
    if (!readToken()) {
      router.replace("/login");
      return;
    }

    const controller = new AbortController();
    Promise.all([
      apiRequest<TaskPage>(listPath, { signal: controller.signal }),
      apiRequest<Assignee[]>("/users", { signal: controller.signal }),
    ])
      .then(([data, assignees]) => {
        if (controller.signal.aborted) return;
        const lastPage = Math.max(1, Math.ceil(data.total / data.page_size));
        if (page > lastPage) {
          router.replace(taskPath(lastPage, filters));
          return;
        }
        setResult({ key: loadKey, data, assignees });
      })
      .catch((error: unknown) => {
        if (!controller.signal.aborted) setResult({ key: loadKey, error: getErrorMessage(error) });
      });

    return () => controller.abort();
  }, [filters, listPath, loadKey, page, router]);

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
      setActionError(`Gagal mengubah status "${task.title}". ${getErrorMessage(error)}`);
    } finally {
      setUpdating(null);
    }
  }

  function cancelDelete() {
    setActionError("");
    setDialog(undefined);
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
      setActionError(`Gagal menghapus tugas. ${getErrorMessage(error)}`);
    } finally {
      setDeleting(false);
    }
  }

  const totalPages = current ? Math.max(1, Math.ceil(current.data.total / current.data.page_size)) : 1;

  return (
    <div className={chatVisible ? "workspace chat-open" : "workspace"}>
      <div className="task-workspace">
        <header className="app-header">
          <div className="app-shell header-content">
            <Brand />
            <div className="header-actions">
              <button className="button button-secondary chat-toggle" ref={chatButton}
                aria-label="Chatbot" aria-expanded={chatVisible} aria-controls="task-chat"
                onClick={() => chatVisible ? closeChat() : openChat()}>
                <Icon name="chat" width={17} height={17} />
                <span className="sr-only sm:not-sr-only">Chatbot</span>
              </button>
              <button className="button button-secondary" onClick={() => {
                clearToken();
                router.replace("/login");
              }}>
                <Icon name="logout" width={17} height={17} />
                <span className="sr-only sm:not-sr-only">Keluar</span>
              </button>
            </div>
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
          {actionError && dialog?.kind !== "delete" && <ErrorAlert message={actionError} />}
          {result && (
            <TaskFilters
              key={taskPath(1, filters)}
              filters={filters}
              assignees={assignees}
              onApply={(next) => router.replace(taskPath(1, next))}
            />
          )}
          <section className="task-panel" aria-label="Daftar tugas" aria-busy={!loaded}>
            {!loaded && <p className="page-message" role="status">Memuat daftar tugas…</p>}
            {loaded && "error" in loaded && (
              <div className="page-message" role="alert">
                <p className="form-error">Daftar tugas gagal dimuat. {loaded.error}</p>
                <button className="button button-secondary mt-3" onClick={() => refresh()}>Coba lagi</button>
              </div>
            )}
            {current && (
              <>
                {current.data.items.length ? (
                  <TaskList
                    tasks={current.data.items}
                    updating={updating}
                    onAsk={openChat}
                    onEdit={(task) => beginAction({ kind: "edit", task })}
                    onDelete={(task) => beginAction({ kind: "delete", task })}
                    onStatusChange={updateStatus}
                  />
                ) : <p className="page-message">{hasFilters ? "Tidak ada tugas yang cocok dengan filter." : "Belum ada tugas."}</p>}
                {totalPages > 1 && (
                  <nav className="pagination" aria-label="Halaman tugas">
                    <span>Halaman {page} dari {totalPages}</span>
                    <div className="flex items-center gap-2">
                      <button className="icon-button" aria-label="Halaman sebelumnya" disabled={page <= 1} onClick={() => router.replace(taskPath(page - 1, filters))}>
                        <Icon name="chevronLeft" width={17} height={17} />
                      </button>
                      <button className="icon-button" aria-label="Halaman berikutnya" disabled={page >= totalPages} onClick={() => router.replace(taskPath(page + 1, filters))}>
                        <Icon name="chevronRight" width={17} height={17} />
                      </button>
                    </div>
                  </nav>
                )}
              </>
            )}
          </section>
        </main>
      </div>

      {dialog && dialog.kind !== "delete" && current && (
        <TaskForm
          task={dialog.kind === "edit" ? dialog.task : undefined}
          assignees={current.assignees}
          onSave={saveTask}
          onClose={() => setDialog(undefined)}
        />
      )}
      {dialog?.kind === "delete" && (
        <Modal title="Hapus tugas" busy={deleting} onClose={cancelDelete}>
          <p className="muted">Hapus tugas <strong>{dialog.task.title}</strong>?</p>
          {actionError && <p className="form-error mt-3" role="alert">{actionError}</p>}
          <div className="dialog-actions mt-6">
            <button className="button button-secondary" onClick={cancelDelete} disabled={deleting}>Batal</button>
            <button className="button button-danger" onClick={() => deleteTask(dialog.task)} disabled={deleting}>
              {deleting ? "Menghapus…" : "Hapus tugas"}
            </button>
          </div>
        </Modal>
      )}
      <ChatPanel visible={chatVisible} onClose={closeChat} inputRef={chatInput}
        message={question} setMessage={setQuestion} />
    </div>
  );
}
