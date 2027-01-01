import { Suspense } from "react";

import { TaskDashboard } from "@/features/tasks/task-dashboard";

export default function TasksPage() {
  return (
    <Suspense fallback={<main className="page-message" role="status">Memuat daftar tugas…</main>}>
      <TaskDashboard />
    </Suspense>
  );
}
