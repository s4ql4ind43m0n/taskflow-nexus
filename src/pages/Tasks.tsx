import { Filter, ScrollText, Trash2 } from "lucide-react";
import { FormEvent, useEffect, useState } from "react";

import { api, getApiErrorMessage } from "../api/client";
import { Modal } from "../components/Modal";
import { TaskCard } from "../components/TaskCard";
import type { Notify, Project, Task, TaskPriority, TaskStatus } from "../types";

type TasksProps = {
  onNotify: (toast: Notify) => void;
};

export function Tasks({ onNotify }: TasksProps) {
  const [tasks, setTasks] = useState<Task[]>([]);
  const [projects, setProjects] = useState<Project[]>([]);
  const [statusFilter, setStatusFilter] = useState("");
  const [priorityFilter, setPriorityFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [busyTaskId, setBusyTaskId] = useState<number | null>(null);
  const [taskToDelete, setTaskToDelete] = useState<Task | null>(null);
  const [form, setForm] = useState({
    title: "",
    description: "",
    due_date: "",
    status: "TODO" as TaskStatus,
    priority: "MEDIUM" as TaskPriority,
    project_id: "",
  });

  async function loadTasks(
    nextStatus = statusFilter,
    nextPriority = priorityFilter,
  ) {
    setLoading(true);
    try {
      const [taskResponse, projectResponse] = await Promise.all([
        api.getTasks({
          limit: 100,
          status: nextStatus ? (nextStatus as TaskStatus) : undefined,
          priority: nextPriority ? (nextPriority as TaskPriority) : undefined,
        }),
        api.getProjects({ limit: 100 }),
      ]);
      setTasks(taskResponse.items);
      setProjects(projectResponse.items);
    } catch (error) {
      onNotify({
        kind: "error",
        title: "Could not load tasks",
        message: getApiErrorMessage(error),
      });
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadTasks();
  }, []);

  async function handleStatusFilter(value: string) {
    setStatusFilter(value);
    await loadTasks(value, priorityFilter);
  }

  async function handlePriorityFilter(value: string) {
    setPriorityFilter(value);
    await loadTasks(statusFilter, value);
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaving(true);
    try {
      await api.createTask({
        title: form.title.trim(),
        description: form.description.trim() || null,
        due_date: form.due_date || null,
        status: form.status,
        priority: form.priority,
        project_id: Number(form.project_id),
      });
      setForm({
        title: "",
        description: "",
        due_date: "",
        status: "TODO",
        priority: "MEDIUM",
        project_id: "",
      });
      await loadTasks();
      onNotify({
        kind: "success",
        title: "Mission registered",
        message: "The task board has a new objective.",
      });
    } catch (error) {
      onNotify({
        kind: "error",
        title: "Task creation failed",
        message: getApiErrorMessage(error),
      });
    } finally {
      setSaving(false);
    }
  }

  async function updateStatus(taskId: number, status: TaskStatus) {
    setBusyTaskId(taskId);
    try {
      const updatedTask = await api.updateTaskStatus(taskId, status);
      setTasks((current) =>
        current.map((task) => (task.id === taskId ? updatedTask : task)),
      );
      onNotify({
        kind: status === "DONE" ? "success" : "info",
        title: status === "DONE" ? "Mission complete" : "Status updated",
        message: updatedTask.title,
      });
    } catch (error) {
      onNotify({
        kind: "error",
        title: "Status update failed",
        message: getApiErrorMessage(error),
      });
    } finally {
      setBusyTaskId(null);
    }
  }

  async function updatePriority(taskId: number, priority: TaskPriority) {
    setBusyTaskId(taskId);
    try {
      const updatedTask = await api.updateTaskPriority(taskId, priority);
      setTasks((current) =>
        current.map((task) => (task.id === taskId ? updatedTask : task)),
      );
      onNotify({
        kind: priority === "HIGH" ? "info" : "success",
        title: "Priority updated",
        message: `${updatedTask.title} is now ${priority}.`,
      });
    } catch (error) {
      onNotify({
        kind: "error",
        title: "Priority update failed",
        message: getApiErrorMessage(error),
      });
    } finally {
      setBusyTaskId(null);
    }
  }

  async function confirmDelete() {
    if (!taskToDelete) {
      return;
    }

    setBusyTaskId(taskToDelete.id);
    try {
      await api.deleteTask(taskToDelete.id);
      setTasks((current) => current.filter((task) => task.id !== taskToDelete.id));
      onNotify({
        kind: "success",
        title: "Task archived",
        message: `${taskToDelete.title} was removed from active missions.`,
      });
    } catch (error) {
      onNotify({
        kind: "error",
        title: "Delete failed",
        message: getApiErrorMessage(error),
      });
    } finally {
      setTaskToDelete(null);
      setBusyTaskId(null);
    }
  }

  const projectTitle = (projectId: number) =>
    projects.find((project) => project.id === projectId)?.title ??
    "Unknown project";

  return (
    <section className="page-space">
      <header className="section-heading">
        <div>
          <p className="text-xs uppercase text-ether">Mission board</p>
          <h1 className="font-display text-4xl font-black text-white">Tasks</h1>
        </div>
        <div className="grid w-full gap-3 sm:w-auto sm:grid-cols-2">
          <label className="label-block">
            <span className="flex items-center gap-2">
              <Filter className="h-4 w-4 text-ether" />
              Status
            </span>
            <select
              className="field mt-2"
              value={statusFilter}
              onChange={(event) => void handleStatusFilter(event.target.value)}
            >
              <option value="">All statuses</option>
              <option value="TODO">TODO</option>
              <option value="IN_PROGRESS">IN_PROGRESS</option>
              <option value="DONE">DONE</option>
            </select>
          </label>
          <label className="label-block">
            <span className="flex items-center gap-2">
              <Filter className="h-4 w-4 text-rune" />
              Priority
            </span>
            <select
              className="field mt-2"
              value={priorityFilter}
              onChange={(event) => void handlePriorityFilter(event.target.value)}
            >
              <option value="">All priorities</option>
              <option value="LOW">LOW</option>
              <option value="MEDIUM">MEDIUM</option>
              <option value="HIGH">HIGH</option>
            </select>
          </label>
        </div>
      </header>

      <div className="grid gap-5 xl:grid-cols-[380px_1fr]">
        <form className="system-panel h-fit p-5" onSubmit={handleSubmit}>
          <div className="flex items-center gap-3">
            <div className="grid h-11 w-11 place-items-center rounded-lg border border-ether/40 bg-ether/10 text-ether">
              <ScrollText className="h-5 w-5" />
            </div>
            <div>
              <p className="text-xs uppercase text-slate-400">New mission</p>
              <h2 className="font-display text-2xl font-bold text-white">
                Create task
              </h2>
            </div>
          </div>

          <div className="mt-6 grid gap-4">
            <label className="label-block">
              Title
              <input
                className="field mt-2"
                value={form.title}
                onChange={(event) =>
                  setForm((current) => ({ ...current, title: event.target.value }))
                }
                placeholder="Write API docs"
                required
              />
            </label>
            <label className="label-block">
              Description
              <textarea
                className="field mt-2 min-h-24 resize-y"
                value={form.description}
                onChange={(event) =>
                  setForm((current) => ({
                    ...current,
                    description: event.target.value,
                  }))
                }
                placeholder="Add tactical details..."
              />
            </label>
            <label className="label-block">
              Project
              <select
                className="field mt-2"
                value={form.project_id}
                onChange={(event) =>
                  setForm((current) => ({
                    ...current,
                    project_id: event.target.value,
                  }))
                }
                required
                disabled={projects.length === 0}
              >
                <option value="">Select a project</option>
                {projects.map((project) => (
                  <option key={project.id} value={project.id}>
                    {project.title}
                  </option>
                ))}
              </select>
            </label>
            <div className="grid gap-3 sm:grid-cols-2">
              <label className="label-block">
                Status
                <select
                  className="field mt-2"
                  value={form.status}
                  onChange={(event) =>
                    setForm((current) => ({
                      ...current,
                      status: event.target.value as TaskStatus,
                    }))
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
                  value={form.priority}
                  onChange={(event) =>
                    setForm((current) => ({
                      ...current,
                      priority: event.target.value as TaskPriority,
                    }))
                  }
                >
                  <option value="LOW">LOW</option>
                  <option value="MEDIUM">MEDIUM</option>
                  <option value="HIGH">HIGH</option>
                </select>
              </label>
            </div>
            <label className="label-block">
              Due date
              <input
                className="field mt-2"
                type="date"
                value={form.due_date}
                onChange={(event) =>
                  setForm((current) => ({
                    ...current,
                    due_date: event.target.value,
                  }))
                }
              />
            </label>
            <button
              className="btn-primary"
              type="submit"
              disabled={saving || projects.length === 0}
            >
              <ScrollText className="h-4 w-4" />
              {saving ? "Creating..." : "Create task"}
            </button>
          </div>
        </form>

        <div className="grid gap-4">
          {loading ? (
            Array.from({ length: 3 }).map((_, index) => (
              <div key={index} className="system-panel h-72 p-5">
                <div className="skeleton-line h-5 w-52" />
                <div className="skeleton-line mt-5 h-7 w-72 max-w-full" />
                <div className="skeleton-line mt-5 h-16 w-full" />
                <div className="skeleton-line mt-5 h-10 w-full" />
              </div>
            ))
          ) : tasks.length === 0 ? (
            <div className="empty-state min-h-80">
              <Trash2 className="h-8 w-8 text-slate-400" />
              <p>No active tasks match the current filters.</p>
            </div>
          ) : (
            tasks.map((task) => (
              <TaskCard
                key={task.id}
                task={task}
                projectTitle={projectTitle(task.project_id)}
                busy={busyTaskId === task.id}
                onStatusChange={updateStatus}
                onPriorityChange={updatePriority}
                onDelete={setTaskToDelete}
              />
            ))
          )}
        </div>
      </div>

      <Modal
        open={Boolean(taskToDelete)}
        title="Archive this task?"
        description="The backend marks tasks as deleted and hides them from active task lists."
        confirmLabel="Archive task"
        tone="danger"
        onClose={() => setTaskToDelete(null)}
        onConfirm={confirmDelete}
      />
    </section>
  );
}
