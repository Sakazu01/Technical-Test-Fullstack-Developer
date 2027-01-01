import { Icon } from "@/components/icon";
import { formatDeadline, statuses, statusNames, type Task, type TaskStatus } from "./types";

export function TaskList({
  tasks,
  updating,
  onAsk,
  onEdit,
  onDelete,
  onStatusChange,
}: {
  tasks: Task[];
  updating: string | null;
  onAsk: (task: Task) => void;
  onEdit: (task: Task) => void;
  onDelete: (task: Task) => void;
  onStatusChange: (task: Task, status: TaskStatus) => void;
}) {
  return (
    <table className="task-table">
      <thead>
        <tr>
          <th scope="col">Judul</th>
          <th scope="col">Status</th>
          <th scope="col">Tenggat</th>
          <th scope="col">Penanggung jawab</th>
          <th scope="col"><span className="sr-only">Aksi</span></th>
        </tr>
      </thead>
      <tbody>
        {tasks.map((task) => (
          <tr key={task.id}>
            <td className="task-title-cell">
              <strong>{task.title}</strong>
              <p>{task.description}</p>
            </td>
            <td data-label="Status">
              <select
                className={`status-select status-${task.status}`}
                aria-label={`Status ${task.title}`}
                value={task.status}
                disabled={updating !== null}
                onChange={(event) => onStatusChange(task, event.target.value as TaskStatus)}
              >
                {statuses.map((status) => <option key={status} value={status}>{statusNames[status]}</option>)}
              </select>
            </td>
            <td data-label="Tenggat"><time dateTime={task.deadline}>{formatDeadline(task.deadline)}</time></td>
            <td data-label="Penanggung jawab">{task.assignee.display_name}</td>
            <td className="task-actions">
              <button type="button" className="icon-button" title="Tanya chatbot tentang tugas ini"
                aria-label={`Tanya tentang ${task.title}`} onClick={() => onAsk(task)}>
                <Icon name="chat" width={17} height={17} />
              </button>
              <button type="button" className="icon-button" aria-label={`Edit ${task.title}`} onClick={() => onEdit(task)}>
                <Icon name="edit" width={17} height={17} />
              </button>
              <button type="button" className="icon-button icon-danger" aria-label={`Hapus ${task.title}`} onClick={() => onDelete(task)}>
                <Icon name="trash" width={17} height={17} />
              </button>
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
