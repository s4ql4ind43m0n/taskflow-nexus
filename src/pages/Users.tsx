import { Mail, Trash2, UserPlus, Users as UsersIcon } from "lucide-react";
import { FormEvent, useEffect, useState } from "react";

import { api, getApiErrorMessage } from "../api/client";
import { Modal } from "../components/Modal";
import type { Notify, Role, User } from "../types";

type UsersProps = {
  onNotify: (toast: Notify) => void;
};

export function Users({ onNotify }: UsersProps) {
  const [users, setUsers] = useState<User[]>([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [userToDelete, setUserToDelete] = useState<User | null>(null);
  const [form, setForm] = useState<{ name: string; email: string; password: string; role: Role }>({
    name: "",
    email: "",
    password: "",
    role: "member",
  });

  async function loadUsers() {
    setLoading(true);
    try {
      const response = await api.getUsers({ limit: 100 });
      setUsers(response.items);
    } catch (error) {
      onNotify({
        kind: "error",
        title: "Could not load users",
        message: getApiErrorMessage(error),
      });
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void loadUsers();
  }, []);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaving(true);
    try {
      await api.createUser({
        name: form.name.trim(),
        email: form.email.trim(),
        password: form.password,
        role: form.role,
      });
      setForm({ name: "", email: "", password: "", role: "member" });
      await loadUsers();
      onNotify({
        kind: "success",
        title: "User created",
        message: "A new operator joined the roster.",
      });
    } catch (error) {
      onNotify({
        kind: "error",
        title: "User creation failed",
        message: getApiErrorMessage(error),
      });
    } finally {
      setSaving(false);
    }
  }

  async function confirmDelete() {
    if (!userToDelete) {
      return;
    }

    try {
      await api.deleteUser(userToDelete.id);
      setUsers((current) =>
        current.filter((user) => user.id !== userToDelete.id),
      );
      onNotify({
        kind: "success",
        title: "User deleted",
        message: `${userToDelete.name} was removed from the roster.`,
      });
    } catch (error) {
      onNotify({
        kind: "error",
        title: "Delete failed",
        message: getApiErrorMessage(error),
      });
    } finally {
      setUserToDelete(null);
    }
  }

  return (
    <section className="page-space">
      <header className="section-heading">
        <div>
          <p className="text-xs uppercase text-ether">Guild roster</p>
          <h1 className="font-display text-4xl font-black text-white">Users</h1>
        </div>
        <span className="rank-pill">{users.length} registered</span>
      </header>

      <div className="grid gap-5 xl:grid-cols-[380px_1fr]">
        <form className="system-panel h-fit p-5" onSubmit={handleSubmit}>
          <div className="flex items-center gap-3">
            <div className="grid h-11 w-11 place-items-center rounded-lg border border-ether/40 bg-ether/10 text-ether">
              <UserPlus className="h-5 w-5" />
            </div>
            <div>
              <p className="text-xs uppercase text-slate-400">New operator</p>
              <h2 className="font-display text-2xl font-bold text-white">
                Create user
              </h2>
            </div>
          </div>

          <div className="mt-6 grid gap-4">
            <label className="label-block">
              Name
              <input
                className="field mt-2"
                value={form.name}
                onChange={(event) =>
                  setForm((current) => ({ ...current, name: event.target.value }))
                }
                placeholder="Jordan Lee"
                required
              />
            </label>
            <label className="label-block">
              Email
              <input
                className="field mt-2"
                type="email"
                value={form.email}
                onChange={(event) =>
                  setForm((current) => ({ ...current, email: event.target.value }))
                }
                placeholder="jordan@example.com"
                required
              />
            </label>
            <label className="label-block">
              Initial password
              <input
                className="field mt-2"
                type="password"
                autoComplete="new-password"
                minLength={8}
                value={form.password}
                onChange={(event) =>
                  setForm((current) => ({ ...current, password: event.target.value }))
                }
                placeholder="At least 8 characters"
                required
              />
            </label>
            <label className="label-block">
              Role
              <select
                className="field mt-2"
                value={form.role}
                onChange={(event) =>
                  setForm((current) => ({ ...current, role: event.target.value as Role }))
                }
              >
                <option value="member">Member: own projects and tasks</option>
                <option value="admin">Admin: everything, including users</option>
              </select>
            </label>
            <button className="btn-primary" type="submit" disabled={saving}>
              <UserPlus className="h-4 w-4" />
              {saving ? "Creating..." : "Create user"}
            </button>
          </div>
        </form>

        <div className="grid gap-4">
          {loading ? (
            Array.from({ length: 3 }).map((_, index) => (
              <div key={index} className="system-panel h-28 p-5">
                <div className="skeleton-line h-5 w-44" />
                <div className="skeleton-line mt-4 h-4 w-64 max-w-full" />
              </div>
            ))
          ) : users.length === 0 ? (
            <div className="empty-state min-h-64">
              <UsersIcon className="h-8 w-8 text-ether" />
              <p>No users yet. Create the first operator to begin.</p>
            </div>
          ) : (
            users.map((user) => (
              <article key={user.id} className="system-panel p-5">
                <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
                  <div className="min-w-0">
                    <h3 className="flex flex-wrap items-center gap-3 font-display text-2xl font-bold text-white">
                      {user.name}
                      <span
                        className={`status-badge font-body ${
                          user.role === "admin"
                            ? "border-relic/40 bg-relic/10 text-relic"
                            : "border-ether/40 bg-ether/10 text-ether"
                        }`}
                      >
                        {user.role}
                      </span>
                    </h3>
                    <p className="mt-2 flex items-center gap-2 text-sm text-slate-400">
                      <Mail className="h-4 w-4 text-ether" />
                      <span className="min-w-0 truncate">{user.email}</span>
                    </p>
                  </div>
                  <button
                    type="button"
                    className="btn-danger"
                    onClick={() => setUserToDelete(user)}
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
        open={Boolean(userToDelete)}
        title="Delete this user?"
        description="Deleting a user also removes their projects and related tasks from the backend."
        confirmLabel="Delete user"
        tone="danger"
        onClose={() => setUserToDelete(null)}
        onConfirm={confirmDelete}
      />
    </section>
  );
}
