import { CalendarDays, ShieldCheck, Trash2 } from "lucide-react";

import type { Task, TaskPriority, TaskStatus } from "../types";

type TaskCardProps = {
  task: Task;
  projectTitle: string;
  onStatusChange: (taskId: number, status: TaskStatus) => void;
  onPriorityChange: (taskId: number, priority: TaskPriority) => void;
  onDelete: (task: Task) => void;
  busy?: boolean;
};

const statusClass: Record<TaskStatus, string> = {
  TODO: "border-slate-400/35 bg-slate-400/10 text-slate-200",
  IN_PROGRESS: "border-ether/40 bg-ether/10 text-ether",
  DONE: "border-success/40 bg-success/10 text-success",
};

const priorityClass: Record<TaskPriority, string> = {
  LOW: "border-success/35 bg-success/10 text-success",
  MEDIUM: "border-relic/35 bg-relic/10 text-relic",
  HIGH: "border-danger/40 bg-danger/10 text-danger",
};

export function formatStatus(status: TaskStatus | string) {
  return status.replace("_", " ");
}

export function TaskCard({
  task,
  projectTitle,
  onStatusChange,
  onPriorityChange,
  onDelete,
  busy = false,
}: TaskCardProps) {
  return (
    <article className="system-panel group p-5 transition duration-300 hover:-translate-y-1 hover:border-ether/45 hover:shadow-neon">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap gap-2">
            <span className={`status-badge ${statusClass[task.status]}`}>
              {formatStatus(task.status)}
            </span>
            <span className={`status-badge ${priorityClass[task.priority]}`}>
              {task.priority}
            </span>
          </div>
          <h3 className="mt-4 font-display text-2xl font-bold text-white">
            {task.title}
          </h3>
        </div>
        <button
          type="button"
          className="icon-button text-danger hover:border-danger/50 hover:text-danger"
          onClick={() => onDelete(task)}
          disabled={busy}
          aria-label={`Delete ${task.title}`}
        >
          <Trash2 className="h-4 w-4" />
        </button>
      </div>

      {task.description ? (
        <p className="mt-3 text-sm leading-6 text-slate-300">{task.description}</p>
      ) : (
        <p className="mt-3 text-sm leading-6 text-slate-500">
          No mission briefing has been added yet.
        </p>
      )}

      <div className="mt-5 grid gap-3 text-sm text-slate-300 sm:grid-cols-2">
        <div className="flex items-center gap-2 rounded-lg border border-white/10 bg-white/[0.03] px-3 py-2">
          <ShieldCheck className="h-4 w-4 text-ether" />
          <span className="min-w-0 truncate">{projectTitle}</span>
        </div>
        <div className="flex items-center gap-2 rounded-lg border border-white/10 bg-white/[0.03] px-3 py-2">
          <CalendarDays className="h-4 w-4 text-relic" />
          <span>{task.due_date || "No due date"}</span>
        </div>
      </div>

      <div className="mt-5 grid gap-3 sm:grid-cols-2">
        <label className="label-block">
          Status
          <select
            className="field mt-2"
            value={task.status}
            disabled={busy}
            onChange={(event) =>
              onStatusChange(task.id, event.target.value as TaskStatus)
            }
          >
            <option value="TODO">TODO</option>
            <option value="IN_PROGRESS">IN_PROGRESS</option>
            <option value="DONE">DONE</option>
          </select>
        </label>
        <label className="label-block">
          Priority
          <select
            className="field mt-2"
            value={task.priority}
            disabled={busy}
            onChange={(event) =>
              onPriorityChange(task.id, event.target.value as TaskPriority)
            }
          >
            <option value="LOW">LOW</option>
            <option value="MEDIUM">MEDIUM</option>
            <option value="HIGH">HIGH</option>
          </select>
        </label>
      </div>
    </article>
  );
}
