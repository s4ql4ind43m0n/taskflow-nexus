import { AlertTriangle, CheckCircle2, Info, X } from "lucide-react";

import type { ToastMessage } from "../types";

type ToastProps = {
  toasts: ToastMessage[];
  onDismiss: (id: number) => void;
};

const iconMap = {
  success: CheckCircle2,
  error: AlertTriangle,
  info: Info,
};

const toneMap = {
  success: "border-success/50 text-success shadow-[0_0_28px_rgba(52,211,153,0.22)]",
  error: "border-danger/50 text-danger shadow-[0_0_28px_rgba(251,113,133,0.2)]",
  info: "border-ether/50 text-ether shadow-neon",
};

export function Toast({ toasts, onDismiss }: ToastProps) {
  return (
    <div className="fixed right-4 top-4 z-50 flex w-[min(360px,calc(100vw-2rem))] flex-col gap-3">
      {toasts.map((toast) => {
        const Icon = iconMap[toast.kind];

        return (
          <div
            key={toast.id}
            className={`animate-toast-in rounded-lg border bg-abyss/90 p-4 text-sm backdrop-blur-xl ${toneMap[toast.kind]}`}
          >
            <div className="flex items-start gap-3">
              <Icon className="mt-0.5 h-5 w-5 shrink-0" />
              <div className="min-w-0 flex-1">
                <p className="font-display text-base font-semibold text-slate-100">
                  {toast.title}
                </p>
                {toast.message ? (
                  <p className="mt-1 text-slate-300">{toast.message}</p>
                ) : null}
              </div>
              <button
                type="button"
                className="rounded-md p-1 text-slate-400 transition hover:bg-white/10 hover:text-white"
                onClick={() => onDismiss(toast.id)}
                aria-label="Dismiss notification"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
          </div>
        );
      })}
    </div>
  );
}
