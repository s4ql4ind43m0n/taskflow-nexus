import type { ReactNode } from "react";

type StatCardProps = {
  title: string;
  value: string | number;
  subtitle: string;
  icon: ReactNode;
  tone?: "blue" | "purple" | "green" | "amber" | "rose";
};

const toneMap = {
  blue: "border-ether/35 bg-ether/10 text-ether",
  purple: "border-rune/35 bg-rune/10 text-rune",
  green: "border-success/35 bg-success/10 text-success",
  amber: "border-relic/35 bg-relic/10 text-relic",
  rose: "border-danger/35 bg-danger/10 text-danger",
};

export function StatCard({
  title,
  value,
  subtitle,
  icon,
  tone = "blue",
}: StatCardProps) {
  return (
    <article className="system-panel group min-h-[154px] p-5 transition duration-300 hover:-translate-y-1 hover:shadow-neon">
      <div className="flex items-start justify-between gap-4">
        <div className="min-w-0">
          <p className="text-xs uppercase text-slate-400">{title}</p>
          <p className="mt-3 font-display text-4xl font-black text-white">
            {value}
          </p>
        </div>
        <div
          className={`grid h-12 w-12 place-items-center rounded-lg border ${toneMap[tone]}`}
        >
          {icon}
        </div>
      </div>
      <p className="mt-4 text-sm leading-6 text-slate-300">{subtitle}</p>
      <div className="mt-4 h-1 overflow-hidden rounded-full bg-white/10">
        <span className="block h-full w-2/3 rounded-full bg-gradient-to-r from-ether via-rune to-success transition-all duration-500 group-hover:w-full" />
      </div>
    </article>
  );
}
