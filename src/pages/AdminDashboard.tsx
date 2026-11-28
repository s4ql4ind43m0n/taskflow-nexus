import {
  AlertTriangle,
  CheckCircle2,
  FolderKanban,
  ListChecks,
  Timer,
  Users,
} from "lucide-react";
import { useEffect, useState } from "react";

import { api, getApiErrorMessage } from "../api/client";
import {
  LoadingPanels,
  Panel,
  ReportTaskList,
  StatusDonut,
  TrendChart,
} from "../components/Charts";
import { StatCard } from "../components/StatCard";
import { days, percent } from "../lib/format";
import type {
  Breakdown,
  Notify,
  OrgSummary,
  ProjectProgressRow,
  TaskListReport,
  TrendResponse,
  WorkloadRow,
} from "../types";

type AdminDashboardProps = {
  onNotify: (toast: Notify) => void;
};

type Reports = {
  summary: OrgSummary;
  trend: TrendResponse;
  workload: WorkloadRow[];
  projects: ProjectProgressRow[];
  status: Breakdown;
  overdue: TaskListReport;
};

export function AdminDashboard({ onNotify }: AdminDashboardProps) {
  const [reports, setReports] = useState<Reports | null>(null);
  const [weeks, setWeeks] = useState(12);
  const [showAllProjects, setShowAllProjects] = useState(false);

  useEffect(() => {
    let cancelled = false;
    async function load() {
      try {
        const r = api.reports;
        const [summary, trend, workload, projects, status, overdue] = await Promise.all([
          r.adminSummary(),
          r.adminTrend({ weeks }),
          r.adminWorkload(),
          r.adminProjects(),
          r.adminStatus(),
          r.adminOverdue({ limit: 8 }),
        ]);
        if (!cancelled) {
          setReports({ summary, trend, workload, projects, status, overdue });
        }
      } catch (error) {
        onNotify({ kind: "error", title: "Reports failed to load", message: getApiErrorMessage(error) });
      }
    }
    void load();
    return () => {
      cancelled = true;
    };
  }, [weeks]);

  if (!reports) {
    return (
      <section className="page-space">
        <Header asOf={null} />
        <LoadingPanels />
      </section>
    );
  }

  const { summary, trend, workload, projects, status, overdue } = reports;
  const sortedProjects = [...projects].sort((a, b) => b.overdue - a.overdue || a.progress - b.progress);
  const visibleProjects = showAllProjects ? sortedProjects : sortedProjects.slice(0, 8);

  return (
    <section className="page-space">
      <Header asOf={summary.as_of} />

      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        <StatCard
          title="Open tasks"
          value={summary.open_tasks.toLocaleString()}
          subtitle={`${summary.in_progress_tasks.toLocaleString()} in progress, across ${summary.projects} projects and ${summary.users} users.`}
          icon={<ListChecks className="h-5 w-5" />}
          tone="blue"
        />
        <StatCard
          title="Overdue"
          value={summary.overdue_tasks.toLocaleString()}
          subtitle="Open tasks whose due date has passed."
          icon={<AlertTriangle className="h-5 w-5" />}
          tone="rose"
        />
        <StatCard
          title="Completion rate"
          value={percent(summary.completion_rate)}
          subtitle={`${summary.done_tasks.toLocaleString()} of ${summary.tasks.toLocaleString()} tasks done; ${summary.completed_last_30_days} in the last 30 days.`}
          icon={<CheckCircle2 className="h-5 w-5" />}
          tone="green"
        />
        <StatCard
          title="Median cycle time"
          value={days(summary.median_cycle_time_days)}
          subtitle="From creation to completion, over all done tasks."
          icon={<Timer className="h-5 w-5" />}
          tone="purple"
        />
      </div>

      <div className="grid gap-5 xl:grid-cols-[1.4fr_0.6fr]">
        <Panel
          eyebrow="Throughput"
          title="Created vs completed per week"
          action={
            <div className="flex gap-1" role="group" aria-label="Time range">
              {[8, 12, 26].map((option) => (
                <button
                  key={option}
                  type="button"
                  className={`rounded-md border px-3 py-1.5 text-xs font-semibold transition ${
                    weeks === option
                      ? "border-ether/45 bg-ether/15 text-ether"
                      : "border-white/10 bg-white/[0.03] text-slate-300 hover:text-white"
                  }`}
                  onClick={() => setWeeks(option)}
                >
                  {option} wk
                </button>
              ))}
            </div>
          }
        >
          <TrendChart points={trend.points} />
        </Panel>
        <Panel eyebrow="Mix" title="Status distribution" tone="text-rune">
          <StatusDonut counts={status.by_status} />
        </Panel>
      </div>

      <div className="grid gap-5 xl:grid-cols-[1.15fr_0.85fr]">
        <Panel eyebrow="People" title="Workload per user">
          <div className="max-h-[430px] overflow-auto">
            <table className="w-full table-fixed text-left text-sm">
              <thead className="sticky top-0 bg-panel text-xs uppercase text-slate-500">
                <tr>
                  <th className="w-[40%] py-2 pr-3 font-medium">User</th>
                  <th className="py-2 pr-3 text-right font-medium">Projects</th>
                  <th className="py-2 pr-3 text-right font-medium">Open</th>
                  <th className="py-2 pr-3 text-right font-medium">Overdue</th>
                  <th className="py-2 text-right font-medium" title="Completed in the last 30 days">Done 30 d</th>
                </tr>
              </thead>
              <tbody>
                {workload.map((row) => (
                  <tr key={row.user_id} className="border-t border-white/5">
                    <td className="py-2 pr-3">
                      <span className="block truncate text-slate-100">{row.name}</span>
                      <span className="block truncate text-xs text-slate-500">
                        {row.email}
                        {row.role === "admin" ? " · admin" : ""}
                      </span>
                    </td>
                    <td className="py-2 pr-3 text-right tabular-nums text-slate-300">{row.projects}</td>
                    <td className="py-2 pr-3 text-right tabular-nums text-slate-100">{row.open_tasks}</td>
                    <td className={`py-2 pr-3 text-right tabular-nums ${row.overdue_tasks ? "text-danger" : "text-slate-500"}`}>
                      {row.overdue_tasks}
                    </td>
                    <td className="py-2 text-right tabular-nums text-success">{row.done_last_30_days}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Panel>

        <Panel
          eyebrow="Delivery"
          title="Project progress"
          tone="text-success"
          action={
            projects.length > 8 ? (
              <button type="button" className="btn-secondary min-h-0 py-1.5 text-xs" onClick={() => setShowAllProjects((v) => !v)}>
                {showAllProjects ? "Show fewer" : `Show all ${projects.length}`}
              </button>
            ) : null
          }
        >
          <p className="-mt-2 mb-4 text-xs text-slate-500">Sorted by overdue tasks, then lowest progress.</p>
          <div className="grid gap-4">
            {visibleProjects.map((project) => (
              <div key={project.project_id}>
                <div className="mb-1.5 flex items-baseline justify-between gap-3 text-sm">
                  <span className="min-w-0 truncate text-slate-100">
                    {project.title}
                    <span className="ml-2 text-xs text-slate-500">{project.owner_name}</span>
                  </span>
                  <span className="shrink-0 tabular-nums text-slate-400">
                    {project.done}/{project.total}
                    {project.overdue ? <span className="ml-2 text-danger">{project.overdue} overdue</span> : null}
                  </span>
                </div>
                <div className="h-2.5 overflow-hidden rounded-full bg-white/[0.06]" title={percent(project.progress)}>
                  <span
                    className="block h-full rounded-full bg-gradient-to-r from-ether via-rune to-success"
                    style={{ width: `${project.progress * 100}%` }}
                  />
                </div>
              </div>
            ))}
          </div>
        </Panel>
      </div>

      <Panel eyebrow="Threat board" title={`Overdue tasks (${overdue.total})`} tone="text-danger">
        <ReportTaskList items={overdue.items} total={overdue.total} showOwner tone="overdue" empty="Nothing is overdue." />
      </Panel>
    </section>
  );
}

function Header({ asOf }: { asOf: string | null }) {
  return (
    <header className="hero-panel">
      <div className="max-w-3xl">
        <p className="text-xs uppercase text-ether">Admin dashboard</p>
        <h1 className="mt-3 font-display text-4xl font-black text-white md:text-6xl">Command center</h1>
        <p className="mt-4 max-w-2xl text-sm leading-7 text-slate-300 md:text-base">
          Organisation-wide delivery: throughput, workload, project progress and
          overdue work, computed by the reports API{asOf ? ` as of ${asOf} (UTC)` : ""}.
        </p>
      </div>
    </header>
  );
}
