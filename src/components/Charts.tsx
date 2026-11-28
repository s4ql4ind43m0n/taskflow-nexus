import { AlertTriangle, CalendarClock, CheckCircle2 } from "lucide-react";
import type { ReactNode } from "react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { dueLabel, weekLabel } from "../lib/format";
import type { CountByKey, TaskListItem, WeeklyPoint } from "../types";
import { formatStatus } from "./TaskCard";

// Series colours come from the Tailwind theme (tailwind.config.ts) and were
// checked for colour-blind separation on the panel background.
export const SERIES = {
  created: "#38bdf8", // ether
  completed: "#34d399", // success
};
export const STATUS_COLORS: Record<string, string> = {
  TODO: "#8b5cf6", // rune
  IN_PROGRESS: "#38bdf8", // ether
  DONE: "#34d399", // success
};
const AXIS = "#94a3b8";
const GRID = "rgba(255,255,255,0.08)";
const SURFACE = "#0d1328";

const tooltipStyle = {
  background: "rgba(8, 11, 24, 0.95)",
  border: "1px solid rgba(255,255,255,0.12)",
  borderRadius: 8,
  color: "#e2e8f0",
  fontSize: 13,
};

export function Panel({
  eyebrow,
  title,
  tone = "text-ether",
  action,
  children,
}: {
  eyebrow: string;
  title: string;
  tone?: string;
  action?: ReactNode;
  children: ReactNode;
}) {
  return (
    <article className="system-panel p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className={`text-xs uppercase ${tone}`}>{eyebrow}</p>
          <h2 className="mt-2 font-display text-2xl font-bold text-white">{title}</h2>
        </div>
        {action}
      </div>
      <div className="mt-5">{children}</div>
    </article>
  );
}

type TrendChartProps = {
  points: WeeklyPoint[];
  series?: Array<"created" | "completed">;
};

/** Tasks created and completed per ISO week (one shared y-axis). */
export function TrendChart({ points, series = ["created", "completed"] }: TrendChartProps) {
  const data = points.map((point) => ({ ...point, label: weekLabel(point.week_start) }));
  return (
    <div>
      <div className="h-72 w-full">
        <ResponsiveContainer width="100%" height="100%">
          <AreaChart data={data} margin={{ top: 8, right: 12, bottom: 0, left: -12 }}>
            <defs>
              {series.map((key) => (
                <linearGradient key={key} id={`fill-${key}`} x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor={SERIES[key]} stopOpacity={0.28} />
                  <stop offset="100%" stopColor={SERIES[key]} stopOpacity={0.02} />
                </linearGradient>
              ))}
            </defs>
            <CartesianGrid stroke={GRID} vertical={false} />
            <XAxis dataKey="label" stroke={AXIS} tickLine={false} axisLine={false} fontSize={12} minTickGap={16} />
            <YAxis stroke={AXIS} tickLine={false} axisLine={false} fontSize={12} allowDecimals={false} />
            <Tooltip
              contentStyle={tooltipStyle}
              labelFormatter={(label) => `Week of ${label}`}
              cursor={{ stroke: "rgba(255,255,255,0.25)" }}
            />
            <Legend wrapperStyle={{ fontSize: 13, color: AXIS }} iconType="plainline" />
            {series.map((key) => (
              <Area
                key={key}
                type="monotone"
                dataKey={key}
                name={key === "created" ? "Created" : "Completed"}
                stroke={SERIES[key]}
                strokeWidth={2}
                fill={`url(#fill-${key})`}
                activeDot={{ r: 5, stroke: SURFACE, strokeWidth: 2 }}
                dot={false}
              />
            ))}
          </AreaChart>
        </ResponsiveContainer>
      </div>
      <details className="mt-3 text-sm text-slate-400">
        <summary className="cursor-pointer select-none">Show as table</summary>
        <div className="mt-2 max-h-56 overflow-auto">
          <table className="w-full text-left">
            <thead className="text-xs uppercase text-slate-500">
              <tr>
                <th className="py-1">Week of</th>
                {series.map((key) => (
                  <th key={key} className="py-1 text-right capitalize">{key}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {points.map((point) => (
                <tr key={point.week_start} className="border-t border-white/5">
                  <td className="py-1">{point.week_start}</td>
                  {series.map((key) => (
                    <td key={key} className="py-1 text-right tabular-nums text-slate-200">{point[key]}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </details>
    </div>
  );
}

/** Donut of task counts per status, with a labelled legend. */
export function StatusDonut({ counts }: { counts: CountByKey[] }) {
  const total = counts.reduce((sum, item) => sum + item.count, 0);
  return (
    <div className="grid items-center gap-5">
      <div className="relative mx-auto h-48 w-48">
        <ResponsiveContainer width="100%" height="100%">
          <PieChart>
            <Pie
              data={counts}
              dataKey="count"
              nameKey="key"
              innerRadius="62%"
              outerRadius="92%"
              paddingAngle={total ? 2 : 0}
              stroke={SURFACE}
              strokeWidth={2}
              isAnimationActive={false}
            >
              {counts.map((item) => (
                <Cell key={item.key} fill={STATUS_COLORS[item.key] ?? AXIS} />
              ))}
            </Pie>
            <Tooltip
              contentStyle={tooltipStyle}
              formatter={(value, name) => [`${value} tasks`, formatStatus(String(name))]}
            />
          </PieChart>
        </ResponsiveContainer>
        <div className="pointer-events-none absolute inset-0 grid place-items-center text-center">
          <div>
            <p className="font-display text-3xl font-black text-white">{total}</p>
            <p className="text-xs text-slate-400">tasks</p>
          </div>
        </div>
      </div>
      <ul className="grid gap-2 text-sm">
        {counts.map((item) => (
          <li key={item.key} className="flex items-center justify-between gap-3">
            <span className="flex items-center gap-2 text-slate-200">
              <span className="h-2.5 w-2.5 rounded-full" style={{ background: STATUS_COLORS[item.key] ?? AXIS }} />
              {formatStatus(item.key)}
            </span>
            <span className="tabular-nums text-slate-300">
              {item.count}
              <span className="ml-2 text-slate-500">
                {total ? `${Math.round((item.count / total) * 100)}%` : "0%"}
              </span>
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}

/** Horizontal bars for a breakdown such as tasks per priority. */
export function CountBars({ counts, colors }: { counts: CountByKey[]; colors: Record<string, string> }) {
  const max = Math.max(1, ...counts.map((item) => item.count));
  return (
    <div className="grid gap-3">
      {counts.map((item) => (
        <div key={item.key}>
          <div className="mb-1.5 flex items-center justify-between text-sm">
            <span className="text-slate-200">{formatStatus(item.key)}</span>
            <span className="tabular-nums text-slate-400">{item.count}</span>
          </div>
          <div className="h-2.5 overflow-hidden rounded-full bg-white/[0.06]">
            <span
              className="block h-full rounded-full"
              style={{ width: `${(item.count / max) * 100}%`, background: colors[item.key] ?? AXIS }}
            />
          </div>
        </div>
      ))}
    </div>
  );
}

export const PRIORITY_COLORS: Record<string, string> = {
  HIGH: "#fb7185", // danger
  MEDIUM: "#f59e0b", // relic
  LOW: "#38bdf8", // ether
};

type TaskListProps = {
  items: TaskListItem[];
  total: number;
  empty: string;
  showOwner?: boolean;
  tone: "overdue" | "upcoming";
};

/** Compact list of overdue or upcoming tasks from a report endpoint. */
export function ReportTaskList({ items, total, empty, showOwner = false, tone }: TaskListProps) {
  if (items.length === 0) {
    return (
      <div className="empty-state">
        <CheckCircle2 className="h-6 w-6 text-success" />
        <p>{empty}</p>
      </div>
    );
  }
  const Icon = tone === "overdue" ? AlertTriangle : CalendarClock;
  return (
    <div className="grid gap-2">
      {items.map((item) => (
        <div
          key={item.id}
          className="flex items-center justify-between gap-3 rounded-lg border border-white/10 bg-white/[0.03] px-4 py-3"
        >
          <div className="min-w-0 flex-1">
            <p className="truncate font-medium text-white">{item.title}</p>
            <p className="truncate text-xs text-slate-400">
              {item.project_title}
              {showOwner ? ` · ${item.owner_name}` : ""} · {formatStatus(item.status)} · {item.priority}
            </p>
          </div>
          <span
            className={`status-badge shrink-0 gap-1.5 whitespace-nowrap ${
              tone === "overdue"
                ? "border-danger/40 bg-danger/10 text-danger"
                : "border-ether/40 bg-ether/10 text-ether"
            }`}
          >
            <Icon className="h-3.5 w-3.5" />
            {dueLabel(item.days_until_due, item.days_overdue)}
          </span>
        </div>
      ))}
      {total > items.length ? (
        <p className="pt-1 text-xs text-slate-500">
          Showing {items.length} of {total}.
        </p>
      ) : null}
    </div>
  );
}

export function LoadingPanels({ count = 4 }: { count?: number }) {
  return (
    <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
      {Array.from({ length: count }).map((_, index) => (
        <div key={index} className="system-panel h-40 overflow-hidden p-5">
          <div className="skeleton-line h-4 w-24" />
          <div className="skeleton-line mt-7 h-10 w-28" />
          <div className="skeleton-line mt-8 h-3 w-full" />
        </div>
      ))}
    </div>
  );
}
