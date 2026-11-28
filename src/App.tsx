import { Activity, RadioTower } from "lucide-react";
import { lazy, Suspense, useEffect, useState } from "react";

import { API_BASE_URL } from "./api/client";
import { useAuth } from "./auth/AuthContext";
import { pagesFor, Sidebar } from "./components/Sidebar";
import { Toast } from "./components/Toast";
import { Login } from "./pages/Login";
import { Projects } from "./pages/Projects";
import { Tasks } from "./pages/Tasks";
import { Users } from "./pages/Users";
import type { Notify, PageKey, ToastMessage } from "./types";

// The dashboards pull in the charting library, so they load on demand.
const AdminDashboard = lazy(() =>
  import("./pages/AdminDashboard").then((module) => ({ default: module.AdminDashboard })),
);
const MyDashboard = lazy(() =>
  import("./pages/MyDashboard").then((module) => ({ default: module.MyDashboard })),
);

export default function App() {
  const { user, restoring, logout } = useAuth();
  const [activePage, setActivePage] = useState<PageKey>("my");
  const [toasts, setToasts] = useState<ToastMessage[]>([]);

  // Land admins on the organisation dashboard and members on their own.
  useEffect(() => {
    if (user) {
      setActivePage(user.role === "admin" ? "admin" : "my");
    }
  }, [user?.id, user?.role]);

  function dismissToast(id: number) {
    setToasts((current) => current.filter((toast) => toast.id !== id));
  }

  function notify(toast: Notify) {
    const id = Date.now() + Math.random();
    setToasts((current) => [...current, { ...toast, id }].slice(-4));
    window.setTimeout(() => dismissToast(id), 4200);
  }

  if (restoring) {
    return (
      <div className="app-root grid min-h-screen place-items-center text-slate-400">
        Restoring session...
      </div>
    );
  }

  if (!user) {
    return <Login />;
  }

  // Members never get admin pages, even if state points at one.
  const allowed = pagesFor(user).map((item) => item.key);
  const page = allowed.includes(activePage) ? activePage : "my";

  function renderPage() {
    switch (page) {
      case "admin":
        return <AdminDashboard onNotify={notify} />;
      case "users":
        return <Users onNotify={notify} />;
      case "projects":
        return <Projects onNotify={notify} />;
      case "tasks":
        return <Tasks onNotify={notify} />;
      case "my":
      default:
        return <MyDashboard onNotify={notify} />;
    }
  }

  return (
    <div className="app-root min-h-screen text-slate-100">
      <div className="mx-auto grid min-h-screen w-full max-w-[1600px] gap-4 p-3 sm:p-4 lg:grid-cols-[288px_1fr] lg:p-5">
        <Sidebar user={user} activePage={page} onNavigate={setActivePage} onLogout={logout} />

        <main className="min-w-0">
          <div className="mb-4 flex flex-col gap-3 rounded-lg border border-white/10 bg-white/[0.03] px-4 py-3 backdrop-blur-xl sm:flex-row sm:items-center sm:justify-between">
            <div className="flex min-w-0 items-center gap-3">
              <span className="grid h-9 w-9 place-items-center rounded-lg border border-success/30 bg-success/10 text-success">
                <Activity className="h-4 w-4" />
              </span>
              <div className="min-w-0">
                <p className="text-xs uppercase text-slate-400">API link</p>
                <p className="truncate text-sm text-slate-200">
                  {API_BASE_URL}
                </p>
              </div>
            </div>
            <div className="flex items-center gap-2 text-sm text-slate-300">
              <RadioTower className="h-4 w-4 text-ether" />
              <span>FastAPI mission control</span>
            </div>
          </div>

          <Suspense fallback={<p className="p-6 text-sm text-slate-400">Loading...</p>}>
            {renderPage()}
          </Suspense>
        </main>
      </div>

      <Toast toasts={toasts} onDismiss={dismissToast} />
    </div>
  );
}
