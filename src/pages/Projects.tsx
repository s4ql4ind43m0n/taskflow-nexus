import { FolderPlus, Filter, Trash2 } from "lucide-react";
import { FormEvent, useEffect, useState } from "react";

import { api, getApiErrorMessage } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { Modal } from "../components/Modal";
import type { Notify, Project, User } from "../types";

type ProjectsProps = {
  onNotify: (toast: Notify) => void;
};

export function Projects({ onNotify }: ProjectsProps) {
  const { user: me } = useAuth();
  const isAdmin = me?.role === "admin";
  const [projects, setProjects] = useState<Project[]>([]);
  const [users, setUsers] = useState<User[]>([]);
  const [filterUserId, setFilterUserId] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [projectToDelete, setProjectToDelete] = useState<Project | null>(null);
  const [form, setForm] = useState({
    title: "",
    description: "",
    user_id: "",
  });

  async function loadProjects(userId = filterUserId) {
    setLoading(true);
    try {
      // Only admins can list users; members own every project they can see.
      const [projectResponse, userResponse] = await Promise.all([
        api.getProjects({
          limit: 100,
          user_id: userId ? Number(userId) : undefined,
        }),
        isAdmin ? api.getUsers({ limit: 100 }) : Promise.resolve(null),
      ]);
      setProjects(projectResponse.items);
      setUsers(userResponse ? userResponse.items : me ? [me] : []);
    } catch (error) {
      onNotify({
        kind: "error",
        title: "Could not load projects",
        message: getApiErrorMessage(error),
      });
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadProjects();
  }, []);

  async function handleFilterChange(userId: string) {
    setFilterUserId(userId);
    await loadProjects(userId);
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaving(true);
    try {
      await api.createProject({
        title: form.title.trim(),
        description: form.description.trim() || null,
        user_id: isAdmin && form.user_id ? Number(form.user_id) : undefined,
      });
      setForm({ title: "", description: "", user_id: "" });
      await loadProjects();
      onNotify({
        kind: "success",
        title: "Project created",
        message: "A new quest line is now active.",
      });
    } catch (error) {
      onNotify({
        kind: "error",
        title: "Project creation failed",
        message: getApiErrorMessage(error),
      });
    } finally {
      setSaving(false);
    }
  }

  async function confirmDelete() {
    if (!projectToDelete) {
      return;
    }

    try {
      await api.deleteProject(projectToDelete.id);
      setProjects((current) =>
        current.filter((project) => project.id !== projectToDelete.id),
      );
      onNotify({
        kind: "success",
        title: "Project deleted",
        message: `${projectToDelete.title} was removed.`,
      });
    } catch (error) {
      onNotify({
        kind: "error",
        title: "Delete failed",
        message: getApiErrorMessage(error),
      });
    } finally {
      setProjectToDelete(null);
    }
  }

  const userName = (userId: number) =>
    users.find((user) => user.id === userId)?.name ?? "Unknown user";

  return (
    <section className="page-space">
      <header className="section-heading">
        <div>
          <p className="text-xs uppercase text-ether">Quest lines</p>
          <h1 className="font-display text-4xl font-black text-white">
            Projects
          </h1>
        </div>
        {isAdmin ? (
        <label className="label-block w-full sm:w-72">
          <span className="flex items-center gap-2">
            <Filter className="h-4 w-4 text-ether" />
            Filter by user
          </span>
          <select
            className="field mt-2"
            value={filterUserId}
            onChange={(event) => void handleFilterChange(event.target.value)}
          >
            <option value="">All users</option>
            {users.map((user) => (
              <option key={user.id} value={user.id}>
                {user.name}
              </option>
            ))}
          </select>
        </label>
        ) : (
          <span className="rank-pill">{projects.length} owned by you</span>
        )}
      </header>

      <div className="grid gap-5 xl:grid-cols-[380px_1fr]">
        <form className="system-panel h-fit p-5" onSubmit={handleSubmit}>
          <div className="flex items-center gap-3">
            <div className="grid h-11 w-11 place-items-center rounded-lg border border-rune/40 bg-rune/10 text-rune">
              <FolderPlus className="h-5 w-5" />
            </div>
            <div>
              <p className="text-xs uppercase text-slate-400">New quest</p>
              <h2 className="font-display text-2xl font-bold text-white">
                Create project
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
                placeholder="Portfolio launch"
                required
              />
            </label>
            <label className="label-block">
              Description
              <textarea
                className="field mt-2 min-h-28 resize-y"
                value={form.description}
                onChange={(event) =>
                  setForm((current) => ({
                    ...current,
                    description: event.target.value,
                  }))
                }
                placeholder="Brief the quest line..."
              />
            </label>
            {isAdmin ? (
            <label className="label-block">
              Owner
              <select
                className="field mt-2"
                value={form.user_id}
                onChange={(event) =>
                  setForm((current) => ({
                    ...current,
                    user_id: event.target.value,
                  }))
                }
                required
                disabled={users.length === 0}
              >
                <option value="">Select a user</option>
                {users.map((user) => (
                  <option key={user.id} value={user.id}>
                    {user.name}
                  </option>
                ))}
              </select>
            </label>
            ) : null}
            <button
              className="btn-primary"
              type="submit"
              disabled={saving}
            >
              <FolderPlus className="h-4 w-4" />
              {saving ? "Creating..." : "Create project"}
            </button>
          </div>
        </form>

        <div className="grid gap-4">
          {loading ? (
            Array.from({ length: 3 }).map((_, index) => (
              <div key={index} className="system-panel h-32 p-5">
                <div className="skeleton-line h-5 w-48" />
                <div className="skeleton-line mt-4 h-4 w-full" />
                <div className="skeleton-line mt-4 h-4 w-40" />
              </div>
            ))
          ) : projects.length === 0 ? (
            <div className="empty-state min-h-64">
              <FolderPlus className="h-8 w-8 text-rune" />
              <p>No projects match this filter.</p>
            </div>
          ) : (
            projects.map((project) => (
              <article key={project.id} className="system-panel p-5">
                <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
                  <div className="min-w-0">
                    <h3 className="font-display text-2xl font-bold text-white">
                      {project.title}
                    </h3>
                    <p className="mt-2 text-sm leading-6 text-slate-300">
                      {project.description || "No project briefing yet."}
                    </p>
                    <p className="mt-4 text-sm text-ether">
                      Owned by {userName(project.user_id)}
                    </p>
                  </div>
                  <button
                    type="button"
                    className="btn-danger"
                    onClick={() => setProjectToDelete(project)}
                  >
                    <Trash2 className="h-4 w-4" />
                    Delete
                  </button>
                </div>
              </article>
            ))
          )}
        </div>
      </div>

      <Modal
        open={Boolean(projectToDelete)}
        title="Delete this project?"
        description="Deleting a project also removes its related tasks from the backend."
        confirmLabel="Delete project"
        tone="danger"
        onClose={() => setProjectToDelete(null)}
        onConfirm={confirmDelete}
      />
    </section>
  );
}
