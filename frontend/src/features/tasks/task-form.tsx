"use client";

import { useState, type FormEvent } from "react";

import { Modal } from "@/components/modal";
import { ErrorAlert } from "@/components/error-alert";
import { ApiError, getErrorMessage } from "@/lib/api";
import { statuses, statusNames, type Assignee, type Task, type TaskInput, type TaskStatus } from "./types";

export function TaskForm({
  task,
  assignees,
  onSave,
  onClose,
}: {
  task?: Task;
  assignees: Assignee[];
  onSave: (input: TaskInput) => Promise<void>;
  onClose: () => void;
}) {
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const [fields, setFields] = useState<Record<string, string>>({});

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pending) return;

    const values = new FormData(event.currentTarget);
    const input: TaskInput = {
      title: String(values.get("title") ?? "").trim(),
      description: String(values.get("description") ?? "").trim(),
      status: values.get("status") as TaskStatus,
      deadline: String(values.get("deadline") ?? ""),
      assignee_id: String(values.get("assignee_id") ?? ""),
    };
    const missing: Record<string, string> = {};
    if (!input.title) missing.title = "Masukkan judul tugas.";
    if (!input.description) missing.description = "Masukkan deskripsi tugas.";
    if (!input.deadline) missing.deadline = "Pilih tanggal tenggat.";
    if (!input.assignee_id) missing.assignee_id = "Pilih penanggung jawab.";
    const first = Object.keys(missing)[0];
    if (first) {
      setFields(missing);
      setError("Lengkapi kolom yang ditandai.");
      event.currentTarget.querySelector<HTMLElement>(`[name="${first}"]`)?.focus();
      return;
    }
    setError("");
    setFields({});
    setPending(true);
    try {
      await onSave(input);
    } catch (cause) {
      setError(`Gagal menyimpan tugas. ${getErrorMessage(cause)}`);
      if (cause instanceof ApiError) setFields(cause.fields ?? {});
    } finally {
      setPending(false);
    }
  }

  return (
    <Modal title={task ? "Edit tugas" : "Tambah tugas"} busy={pending} onClose={onClose}>
      <form noValidate onSubmit={submit} className="form-stack">
        {error && <ErrorAlert message={error} />}
        <label className="field">
          Judul
          <input name="title" defaultValue={task?.title} maxLength={120} required aria-invalid={!!fields.title} />
          {fields.title && <span className="field-error">{fields.title}</span>}
        </label>
        <label className="field">
          Deskripsi
          <textarea name="description" defaultValue={task?.description} rows={4} maxLength={2000} required aria-invalid={!!fields.description} />
          {fields.description && <span className="field-error">{fields.description}</span>}
        </label>
        <div className="form-columns">
          <label className="field">
            Status
            <select name="status" defaultValue={task?.status ?? "todo"} required aria-invalid={!!fields.status}>
              {statuses.map((status) => <option key={status} value={status}>{statusNames[status]}</option>)}
            </select>
            {fields.status && <span className="field-error">{fields.status}</span>}
          </label>
          <label className="field">
            Tenggat
            <input name="deadline" type="date" defaultValue={task?.deadline} required aria-invalid={!!fields.deadline} />
            {fields.deadline && <span className="field-error">{fields.deadline}</span>}
          </label>
        </div>
        <label className="field">
          Penanggung jawab
          <select name="assignee_id" defaultValue={task?.assignee_id ?? ""} required aria-invalid={!!fields.assignee_id}>
            <option value="" disabled>Pilih pengguna</option>
            {assignees.map((user) => <option key={user.id} value={user.id}>{user.display_name}</option>)}
          </select>
          {fields.assignee_id && <span className="field-error">{fields.assignee_id}</span>}
        </label>
        <div className="dialog-actions">
          <button className="button button-secondary" type="button" onClick={onClose} disabled={pending}>Batal</button>
          <button className="button button-primary" type="submit" disabled={pending}>
            {pending ? "Menyimpan…" : "Simpan tugas"}
          </button>
        </div>
      </form>
    </Modal>
  );
}
