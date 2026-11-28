import { AlertTriangle, CalendarClock, CheckCircle2, ListChecks } from "lucide-react";
import { useEffect, useState } from "react";

import { api, getApiErrorMessage } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import {
  CountBars,
  LoadingPanels,
  Panel,
  PRIORITY_COLORS,
  ReportTaskList,
  StatusDonut,
  TrendChart,
} from "../components/Charts";
import { StatCard } from "../components/StatCard";
import { days, percent } from "../lib/format";
import type { Breakdown, Notify, PersonalSummary, TaskListReport, TrendResponse } from "../types";

type MyDashboardProps = {
  onNotify: (toast: Notify) => void;
};

type Reports = {
  summary: PersonalSummary;
  breakdown: Breakdown;
  trend: TrendResponse;
  upcoming: TaskListReport;
  overdue: TaskListReport;
};

export function MyDashboard({ onNotify }: MyDashboardProps) {
  const { user } = useAuth();
  const [reports, setReports] = useState<Reports | null>(null);

  useEffect(() => {
    let cancelled = false;
    async function load() {
      try {
        const r = api.reports;
        const [summary, breakdown, trend, upcoming, overdue] = await Promise.all([
          r.mySummary(),
          r.myBreakdown(),
          r.myTrend({ weeks: 12 }),
          r.myUpcoming({ days: 7, limit: 10 }),
          r.myOverdue({ limit: 10 }),
        ]);
        if (!cancelled) {
          setReports({ summary, breakdown, trend, upcoming, overdue });
        }
      } catch (error) {
        onNotify({ kind: "error", title: "Your reports failed to load", message: getApiErrorMessage(error) });
      }
    }
    void load();
    return () => {
      cancelled = true;
    };
  }, []);

  const firstName = user?.name.split(" ")[0] ?? "there";

  if (!reports) {
    return (
      <section className="page-space">
        <Header name={firstName} />
        <LoadingPanels />
      </section>
    );
  }

  const { summary, breakdown, trend, upcoming, overdue } = reports;

  return (
    <section className="page-space">
      <Header name={firstName} />

      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
        <StatCard
          title="My open tasks"
          value={summary.open_tasks}
          subtitle={`${summary.in_progress_tasks} in progress across ${summary.projects} projects you own.`}
          icon={<ListChecks className="h-5 w-5" />}
          tone="blue"
        />
        <StatCard
          title="Due in 7 days"
          value={summary.due_next_7_days}
          subtitle="Open tasks due today or within the next week."
          icon={<CalendarClock className="h-5 w-5" />}
          tone="amber"
        />
        <StatCard
          title="Overdue"
          value={summary.overdue_tasks}
          subtitle="Open tasks past their due date."
          icon={<AlertTriangle className="h-5 w-5" />}
          tone="rose"
        />
        <StatCard
          title="Completed, 30 days"
          value={summary.completed_last_30_days}
          subtitle={`Completion rate ${percent(summary.completion_rate)}; median cycle time ${days(summary.median_cycle_time_days)}.`}
          icon={<CheckCircle2 className="h-5 w-5" />}
          tone="green"
        />
      </div>

      <div className="grid gap-5 xl:grid-cols-[1.4fr_0.6fr]">
        <Panel eyebrow="My throughput" title="Completed per week (last 12 weeks)">
          <TrendChart points={trend.points} series={["completed"]} />
        </Panel>
        <Panel eyebrow="My mix" title="Status and priority" tone="text-rune">
          <StatusDonut counts={breakdown.by_status} />
          <div className="mt-6">
            <p className="mb-3 text-xs uppercase text-slate-500">By priority</p>
            <CountBars counts={breakdown.by_priority} colors={PRIORITY_COLORS} />
          </div>
        </Panel>
      </div>

      <div className="grid gap-5 xl:grid-cols-2">
        <Panel eyebrow="Next up" title={`Due in the next 7 days (${upcoming.total})`} tone="text-relic">
          <ReportTaskList items={upcoming.items} total={upcoming.total} tone="upcoming" empty="Nothing due this week." />
        </Panel>
        <Panel eyebrow="Catch up" title={`Overdue (${overdue.total})`} tone="text-danger">
          <ReportTaskList items={overdue.items} total={overdue.total} tone="overdue" empty="Nothing overdue. Nice work." />
        </Panel>
      </div>
    </section>
  );
}

function Header({ name }: { name: string }) {
  return (
    <header className="hero-panel">
      <div className="max-w-3xl">
        <p className="text-xs uppercase text-ether">My dashboard</p>
        <h1 className="mt-3 font-display text-4xl font-black text-white md:text-6xl">Welcome back, {name}</h1>
        <p className="mt-4 max-w-2xl text-sm leading-7 text-slate-300 md:text-base">
          Your own projects and tasks: what is due, what slipped, and how much
          you have shipped week by week.
        </p>
      </div>
    </header>
  );
}
