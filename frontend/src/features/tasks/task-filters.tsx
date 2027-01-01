import type { FormEvent } from "react";
import { statuses, statusNames, type Assignee } from "./types";

export type Filters = { q: string; status: string; assigneeId: string };
export const emptyFilters: Filters = { q: "", status: "", assigneeId: "" };

export function taskPath(page: number, filters: Filters) {
  const params = new URLSearchParams();
  if (page > 1) params.set("page", String(page));
  if (filters.q) params.set("q", filters.q);
  if (filters.status) params.set("status", filters.status);
  if (filters.assigneeId) params.set("assignee_id", filters.assigneeId);
  return params.size ? `/tasks?${params}` : "/tasks";
}

export function TaskFilters({
  filters,
  assignees,
  onApply,
}: {
  filters: Filters;
  assignees: Assignee[];
  onApply: (value: Filters) => void;
}) {
  const hasFilters = Boolean(filters.q || filters.status || filters.assigneeId);

  function apply(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    onApply({
      q: String(form.get("q") ?? "").trim(),
      status: String(form.get("status") ?? ""),
      assigneeId: String(form.get("assignee_id") ?? ""),
    });
  }

  return (
    <form className="task-filters" aria-label="Cari dan filter tugas" onSubmit={apply}>
      <label className="field">
        Cari tugas
        <input type="search" name="q" placeholder="Judul atau deskripsi" defaultValue={filters.q} maxLength={120} />
      </label>
      <label className="field">
        Filter status
        <select name="status" defaultValue={filters.status}>
          <option value="">Semua status</option>
          {statuses.map((status) => <option key={status} value={status}>{statusNames[status]}</option>)}
        </select>
      </label>
      <label className="field">
        Filter penanggung jawab
        <select name="assignee_id" defaultValue={filters.assigneeId}>
          <option value="">Semua pengguna</option>
          {assignees.map((user) => <option key={user.id} value={user.id}>{user.display_name}</option>)}
        </select>
      </label>
      <div className="filter-actions">
        <button className="button button-secondary" type="submit">Terapkan</button>
        {hasFilters && (
          <button className="button button-secondary" type="button" onClick={() => onApply(emptyFilters)}>
            Reset filter
          </button>
        )}
      </div>
    </form>
  );
}
