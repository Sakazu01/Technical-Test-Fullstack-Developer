export const statuses = ["todo", "in_progress", "done"] as const;
export type TaskStatus = (typeof statuses)[number];

export const statusNames: Record<TaskStatus, string> = {
  todo: "Todo",
  in_progress: "In Progress",
  done: "Done",
};

export type Assignee = {
  id: string;
  display_name: string;
};

export type TaskInput = {
  title: string;
  description: string;
  status: TaskStatus;
  deadline: string;
  assignee_id: string;
};

export type Task = TaskInput & {
  id: string;
  assignee: Assignee;
  created_at: string;
  updated_at: string;
};

export type TaskPage = {
  items: Task[];
  total: number;
  page: number;
  page_size: number;
};

const deadlineFormatter = new Intl.DateTimeFormat("id-ID", {
  day: "numeric",
  month: "short",
  year: "numeric",
  timeZone: "UTC",
});

export function formatDeadline(date: string) {
  return deadlineFormatter.format(new Date(`${date}T00:00:00Z`));
}
