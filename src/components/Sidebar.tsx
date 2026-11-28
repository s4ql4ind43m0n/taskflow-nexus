import {
  Gauge,
  KanbanSquare,
  LayoutDashboard,
  LogOut,
  ScrollText,
  UserRound,
  Users,
} from "lucide-react";

import type { PageKey, User } from "../types";

type SidebarProps = {
  user: User;
  activePage: PageKey;
  onNavigate: (page: PageKey) => void;
  onLogout: () => void;
};

type NavItem = {
  key: PageKey;
  label: string;
  helper: string;
  icon: typeof LayoutDashboard;
  adminOnly?: boolean;
};

export const navItems: NavItem[] = [
  { key: "admin", label: "Command", helper: "Admin dashboard", icon: LayoutDashboard, adminOnly: true },
  { key: "my", label: "My dashboard", helper: "Personal overview", icon: UserRound },
  { key: "users", label: "Users", helper: "Guild roster", icon: Users, adminOnly: true },
  { key: "projects", label: "Projects", helper: "Quest lines", icon: KanbanSquare },
  { key: "tasks", label: "Tasks", helper: "Mission board", icon: ScrollText },
];

export function pagesFor(user: User): NavItem[] {
  return navItems.filter((item) => !item.adminOnly || user.role === "admin");
}

export function Sidebar({ user, activePage, onNavigate, onLogout }: SidebarProps) {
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
        {pagesFor(user).map((item) => {
          const Icon = item.icon;
          const isActive = activePage === item.key;

          return (
            <button
              key={item.key}
              type="button"
              className={`nav-item ${isActive ? "nav-item-active" : ""}`}
              aria-current={isActive ? "page" : undefined}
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
        <p className="text-xs uppercase text-relic">Signed in</p>
        <p className="mt-2 truncate font-display text-lg font-bold text-white">{user.name}</p>
        <p className="truncate text-xs text-slate-400">{user.email}</p>
        <div className="mt-3 flex items-center justify-between gap-3">
          <span
            className={`status-badge ${
              user.role === "admin"
                ? "border-relic/40 bg-relic/10 text-relic"
                : "border-ether/40 bg-ether/10 text-ether"
            }`}
          >
            {user.role === "admin" ? "Admin" : "Member"}
          </span>
          <button type="button" className="btn-secondary min-h-0 px-3 py-1.5 text-xs" onClick={onLogout}>
            <LogOut className="h-3.5 w-3.5" />
            Log out
          </button>
        </div>
      </div>
    </aside>
  );
}
