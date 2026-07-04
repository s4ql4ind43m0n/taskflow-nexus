import {
  Gauge,
  KanbanSquare,
  LayoutDashboard,
  ScrollText,
  Users,
} from "lucide-react";

import type { PageKey } from "../types";

type SidebarProps = {
  activePage: PageKey;
  onNavigate: (page: PageKey) => void;
};

const navItems: Array<{
  key: PageKey;
  label: string;
  helper: string;
  icon: typeof LayoutDashboard;
}> = [
  {
    key: "dashboard",
    label: "Command",
    helper: "Overview",
    icon: LayoutDashboard,
  },
  {
    key: "users",
    label: "Users",
    helper: "Guild roster",
    icon: Users,
  },
  {
    key: "projects",
    label: "Projects",
    helper: "Quest lines",
    icon: KanbanSquare,
  },
  {
    key: "tasks",
    label: "Tasks",
    helper: "Mission board",
    icon: ScrollText,
  },
];

export function Sidebar({ activePage, onNavigate }: SidebarProps) {
  return (
    <aside className="sidebar-panel">
      <div className="flex items-center gap-3 px-3 py-2">
        <div className="grid h-11 w-11 place-items-center rounded-lg border border-ether/40 bg-ether/10 shadow-neon">
          <Gauge className="h-5 w-5 text-ether" />
        </div>
        <div className="min-w-0">
          <p className="font-display text-xl font-bold text-white">
            Taskflow Nexus
          </p>
          <p className="text-xs text-slate-400">Ranked productivity console</p>
        </div>
      </div>

      <nav className="mt-6 grid gap-2">
        {navItems.map((item) => {
          const Icon = item.icon;
          const isActive = activePage === item.key;

          return (
            <button
              key={item.key}
              type="button"
              className={`nav-item ${isActive ? "nav-item-active" : ""}`}
              onClick={() => onNavigate(item.key)}
            >
              <Icon className="h-5 w-5 shrink-0" />
              <span className="min-w-0 text-left">
                <span className="block font-display text-base font-semibold">
                  {item.label}
                </span>
                <span className="block text-xs text-slate-400">
                  {item.helper}
                </span>
              </span>
            </button>
          );
        })}
      </nav>

      <div className="mt-auto rounded-lg border border-white/10 bg-white/[0.03] p-4">
        <p className="text-xs uppercase text-relic">Current rank</p>
        <div className="mt-3 flex items-end justify-between gap-3">
          <p className="font-display text-4xl font-black text-white">A</p>
          <p className="text-right text-xs leading-5 text-slate-400">
            Active API sync
            <span className="mt-1 block text-success">Online when backend runs</span>
          </p>
        </div>
      </div>
    </aside>
  );
}
