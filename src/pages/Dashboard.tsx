import {
  AlertTriangle,
  CheckCircle2,
  Flame,
  FolderKanban,
  ListChecks,
  Users,
} from "lucide-react";
import { useEffect, useState } from "react";

import { api, getApiErrorMessage } from "../api/client";
import { StatCard } from "../components/StatCard";
import { formatStatus } from "../components/TaskCard";
import type { Notify, Project, Task } from "../types";

type DashboardProps = {
  onNotify: (toast: Notify) => void;
};

type DashboardState = {
  totalUsers: number;
  totalProjects: number;
  totalTasks: number;
  statusCounts: {
    TODO: number;
    IN_PROGRESS: number;
    DONE: number;
  };
  highPriorityCount: number;
  highPriorityTasks: Task[];
  projects: Project[];
};

const initialState: DashboardState = {
  totalUsers: 0,
  totalProjects: 0,
  totalTasks: 0,
  statusCounts: {
    TODO: 0,
    IN_PROGRESS: 0,
    DONE: 0,
  },
  highPriorityCount: 0,
  highPriorityTasks: [],
  projects: [],
};

export function Dashboard({ onNotify }: DashboardProps) {
  const [dashboard, setDashboard] = useState<DashboardState>(initialState);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function loadDashboard() {
      setLoading(true);
      try {
        const [
          users,
          projects,
          tasks,
          todo,
          inProgress,
          done,
          highPriority,
        ] = await Promise.all([
          api.getUsers({ limit: 100 }),
          api.getProjects({ limit: 100 }),
          api.getTasks({ limit: 100 }),
          api.getTasks({ limit: 1, status: "TODO" }),
          api.getTasks({ limit: 1, status: "IN_PROGRESS" }),
          api.getTasks({ limit: 1, status: "DONE" }),
          api.getTasks({ limit: 5, priority: "HIGH" }),
        ]);

        setDashboard({
          totalUsers: users.total,
          totalProjects: projects.total,
          totalTasks: tasks.total,
          statusCounts: {
            TODO: todo.total,
            IN_PROGRESS: inProgress.total,
            DONE: done.total,
          },
          highPriorityCount: highPriority.total,
          highPriorityTasks: highPriority.items,
          projects: projects.items,
        });
      } catch (error) {
        onNotify({
          kind: "error",
          title: "Dashboard sync failed",
          message: getApiErrorMessage(error),
        });
      } finally {
        setLoading(false);
      }
    }

    void loadDashboard();
  }, []);

  const completionRate =
    dashboard.totalTasks === 0
      ? 0
      : Math.round((dashboard.statusCounts.DONE / dashboard.totalTasks) * 100);

  const getProjectTitle = (projectId: number) =>
    dashboard.projects.find((project) => project.id === projectId)?.title ??
    "Unassigned project";

  if (loading) {
    return (
      <section className="page-space">
        <PageHeader />
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
          {Array.from({ length: 4 }).map((_, index) => (
            <div key={index} className="system-panel h-40 overflow-hidden p-5">
              <div className="skeleton-line h-4 w-24" />
              <div className="skeleton-line mt-7 h-10 w-28" />
              <div className="skeleton-line mt-8 h-3 w-full" />
            </div>
          ))}
        </div>
      </section>
    );
  }

  return (
    <section className="page-space">
      <PageHeader />

      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        <StatCard
          title="Users"
          value={dashboard.totalUsers}
          subtitle="Active operators registered in the API."
          icon={<Users className="h-5 w-5" />}
          tone="blue"
        />
        <StatCard
          title="Projects"
          value={dashboard.totalProjects}
          subtitle="Quest lines currently tracked."
          icon={<FolderKanban className="h-5 w-5" />}
          tone="purple"
        />
        <StatCard
          title="Tasks"
          value={dashboard.totalTasks}
          subtitle={`${completionRate}% completion across visible missions.`}
          icon={<ListChecks className="h-5 w-5" />}
          tone="green"
        />
        <StatCard
          title="High priority"
          value={dashboard.highPriorityCount}
          subtitle="Critical missions demanding attention."
          icon={<Flame className="h-5 w-5" />}
          tone="rose"
        />
      </div>

      <div className="grid gap-5 xl:grid-cols-[1.1fr_0.9fr]">
        <article className="system-panel p-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <p className="text-xs uppercase text-ether">Mission status</p>
              <h2 className="mt-2 font-display text-2xl font-bold text-white">
                Progress matrix
              </h2>
            </div>
            <span className="rank-pill">Completion {completionRate}%</span>
          </div>

          <div className="mt-6 grid gap-4">
            {Object.entries(dashboard.statusCounts).map(([status, count]) => {
              const width =
                dashboard.totalTasks === 0
                  ? 0
                  : Math.max(8, Math.round((count / dashboard.totalTasks) * 100));

              return (
                <div key={status}>
                  <div className="mb-2 flex items-center justify-between gap-3 text-sm">
                    <span className="font-medium text-slate-200">
                      {formatStatus(status as keyof DashboardState["statusCounts"])}
                    </span>
                    <span className="text-slate-400">{count} tasks</span>
                  </div>
                  <div className="h-3 overflow-hidden rounded-full border border-white/10 bg-white/[0.04]">
                    <span
                      className="block h-full rounded-full bg-gradient-to-r from-ether via-rune to-success"
                      style={{ width: `${width}%` }}
                    />
                  </div>
                </div>
              );
            })}
          </div>
        </article>

        <article className="system-panel p-5">
          <div className="flex items-center justify-between gap-4">
            <div>
              <p className="text-xs uppercase text-danger">Threat board</p>
              <h2 className="mt-2 font-display text-2xl font-bold text-white">
                High-priority missions
              </h2>
            </div>
            <AlertTriangle className="h-6 w-6 text-danger" />
          </div>

          <div className="mt-5 grid gap-3">
            {dashboard.highPriorityTasks.length === 0 ? (
              <div className="empty-state">
                <CheckCircle2 className="h-6 w-6 text-success" />
                <p>No high-priority tasks are active.</p>
              </div>
            ) : (
              dashboard.highPriorityTasks.map((task) => (
                <div
                  key={task.id}
                  className="rounded-lg border border-white/10 bg-white/[0.03] p-4"
                >
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <p className="font-display text-lg font-semibold text-white">
                      {task.title}
                    </p>
                    <span className="status-badge border-danger/40 bg-danger/10 text-danger">
                      HIGH
                    </span>
                  </div>
                  <p className="mt-2 text-sm text-slate-400">
                    {getProjectTitle(task.project_id)}
                  </p>
                </div>
              ))
            )}
          </div>
        </article>
      </div>
    </section>
  );
}

function PageHeader() {
  return (
    <header className="hero-panel">
      <div className="max-w-3xl">
        <p className="text-xs uppercase text-ether">System dashboard</p>
        <h1 className="mt-3 font-display text-4xl font-black text-white md:text-6xl">
          Command center
        </h1>
        <p className="mt-4 max-w-2xl text-sm leading-7 text-slate-300 md:text-base">
          Monitor users, quest lines, and mission pressure from one neon control
          deck connected directly to your FastAPI backend.
        </p>
      </div>
    </header>
  );
}
