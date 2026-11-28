import { Gauge, KeyRound, LogIn, ShieldAlert } from "lucide-react";
import { FormEvent, useState } from "react";

import { API_BASE_URL, getApiErrorMessage } from "../api/client";
import { useAuth } from "../auth/AuthContext";

// Fictional accounts created by scripts/generate_demo_data.py. Shown only in
// the Vite dev server, never in a production build.
const DEMO_LOGINS = [
  { label: "Admin", email: "admin@example.com", password: "demo-admin-2026" },
  { label: "Member", email: "alex.rivera@example.com", password: "demo-member-2026" },
];

export function Login() {
  const { login, sessionExpired } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await login(email.trim(), password);
    } catch (err) {
      setError(getApiErrorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="app-root grid min-h-screen place-items-center p-4 text-slate-100">
      <div className="grid w-full max-w-5xl gap-5 lg:grid-cols-[1.1fr_0.9fr]">
        <section className="hero-panel flex flex-col justify-between gap-8">
          <div className="flex items-center gap-3">
            <div className="grid h-11 w-11 place-items-center rounded-lg border border-ether/40 bg-ether/10 shadow-neon">
              <Gauge className="h-5 w-5 text-ether" />
            </div>
            <div>
              <p className="font-display text-xl font-bold text-white">Taskflow Nexus</p>
              <p className="text-xs text-slate-400">Ranked productivity console</p>
            </div>
          </div>
          <div>
            <p className="text-xs uppercase text-ether">Secure access</p>
            <h1 className="mt-3 font-display text-4xl font-black text-white md:text-6xl">
              Sign in to the command deck
            </h1>
            <p className="mt-4 max-w-xl text-sm leading-7 text-slate-300 md:text-base">
              Admins see the whole organisation: workload, project progress and
              delivery trends. Members see their own projects, tasks and a
              personal dashboard.
            </p>
          </div>
          <p className="truncate text-xs text-slate-500">API: {API_BASE_URL}</p>
        </section>

        <form className="system-panel grid gap-5 p-6" onSubmit={handleSubmit}>
          <div className="flex items-center gap-3">
            <div className="grid h-11 w-11 place-items-center rounded-lg border border-rune/40 bg-rune/10 text-rune">
              <KeyRound className="h-5 w-5" />
            </div>
            <div>
              <p className="text-xs uppercase text-slate-400">Account</p>
              <h2 className="font-display text-2xl font-bold text-white">Log in</h2>
            </div>
          </div>

          {sessionExpired && !error ? (
            <p className="rounded-lg border border-relic/35 bg-relic/10 p-3 text-sm text-relic">
              Your session expired. Please sign in again.
            </p>
          ) : null}
          {error ? (
            <p role="alert" className="flex items-center gap-2 rounded-lg border border-danger/40 bg-danger/10 p-3 text-sm text-danger">
              <ShieldAlert className="h-4 w-4 shrink-0" />
              {error}
            </p>
          ) : null}

          <label className="label-block">
            Email
            <input
              className="field mt-2"
              type="email"
              autoComplete="username"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              placeholder="you@example.com"
              required
            />
          </label>
          <label className="label-block">
            Password
            <input
              className="field mt-2"
              type="password"
              autoComplete="current-password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              required
            />
          </label>
          <button className="btn-primary" type="submit" disabled={busy}>
            <LogIn className="h-4 w-4" />
            {busy ? "Signing in..." : "Sign in"}
          </button>

          {import.meta.env.DEV ? (
            <div className="rounded-lg border border-white/10 bg-white/[0.03] p-4 text-sm">
              <p className="text-xs uppercase text-slate-400">
                Local demo accounts (fictional data, dev server only)
              </p>
              <div className="mt-3 grid gap-2 sm:grid-cols-2">
                {DEMO_LOGINS.map((demo) => (
                  <button
                    key={demo.email}
                    type="button"
                    className="btn-secondary justify-start text-left"
                    onClick={() => {
                      setEmail(demo.email);
                      setPassword(demo.password);
                    }}
                  >
                    <span>
                      <span className="block font-semibold">{demo.label}</span>
                      <span className="block text-xs text-slate-400">{demo.email}</span>
                    </span>
                  </button>
                ))}
              </div>
            </div>
          ) : null}
        </form>
      </div>
    </div>
  );
}
