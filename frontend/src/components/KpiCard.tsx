import type { ReactNode } from "react";

export function KpiCard({
  label,
  value,
  subtext,
  accent = "emerald",
  icon,
}: {
  label: string;
  value: string;
  subtext?: string;
  accent?: "emerald" | "sky" | "amber" | "rose" | "violet";
  icon?: ReactNode;
}) {
  const ringMap = {
    emerald: "border-emerald-500/25 bg-emerald-500/5 text-emerald-400",
    sky: "border-sky-500/25 bg-sky-500/5 text-sky-400",
    amber: "border-amber-500/25 bg-amber-500/5 text-amber-400",
    rose: "border-rose-500/25 bg-rose-500/5 text-rose-400",
    violet: "border-violet-500/25 bg-violet-500/5 text-violet-400",
  };

  return (
    <div className="rounded-xl border border-slate-800/90 bg-slate-900/70 p-4 shadow-sm backdrop-blur-sm">
      <div className="flex items-center justify-between gap-2">
        <span className="text-xs font-medium uppercase tracking-wider text-slate-400">
          {label}
        </span>
        {icon && (
          <span className={`rounded-lg border p-1.5 ${ringMap[accent]}`}>{icon}</span>
        )}
      </div>
      <div className="mt-2 font-mono text-2xl font-semibold tracking-tight text-slate-50">
        {value}
      </div>
      {subtext && <p className="mt-1 text-xs text-slate-400">{subtext}</p>}
    </div>
  );
}
