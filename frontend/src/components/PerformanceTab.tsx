"use client";

import { useState } from "react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Activity, Calculator, TrendingUp } from "lucide-react";
import type { AnalyzePayload, AnalyzeResponse } from "@/lib/types";
import { KpiCard } from "./KpiCard";

function formatInr(val: number): string {
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 0,
  }).format(val);
}

export function PerformanceTab({
  data,
  params,
  onParamsChange,
}: {
  data: AnalyzeResponse;
  params: AnalyzePayload;
  onParamsChange: (next: Partial<AnalyzePayload>) => void;
}) {
  const { performance, benchmark_name } = data;
  const pm = performance.portfolio_metrics;
  const xirr = performance.xirr;
  const [rollWindow, setRollWindow] = useState<"1y" | "3y">("1y");

  const rollingData = rollWindow === "1y" ? performance.rolling_1y : performance.rolling_3y;
  const cfLabel =
    xirr.mode === "lump_sum"
      ? `1 lump sum (${xirr.start_date})`
      : `${xirr.installment_count} monthly SIPs (${xirr.start_date})`;

  return (
    <div className="space-y-6">
      {/* 4 Balanced KPIs (2x2 on tablet, 4x1 on desktop) */}
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <KpiCard
          label="5Y CAGR vs Benchmark"
          value={pm.cagr_5y_pct !== null ? `${pm.cagr_5y_pct.toFixed(2)}%` : "—"}
          subtext={`Bench: ${pm.benchmark_cagr_5y_pct?.toFixed(2) ?? "—"}% | 3Y: ${pm.cagr_3y_pct?.toFixed(2) ?? "—"}% | 1Y: ${pm.cagr_1y_pct?.toFixed(2) ?? "—"}%`}
          accent="emerald"
          icon={<TrendingUp className="h-4 w-4" />}
        />
        <KpiCard
          label={params.sip_mode === "sip" ? "SIP Cashflow XIRR" : "Lump-Sum XIRR"}
          value={xirr.portfolio_xirr_pct !== null ? `${xirr.portfolio_xirr_pct.toFixed(2)}%` : "—"}
          subtext={`Bench XIRR: ${xirr.benchmark_xirr_pct?.toFixed(2) ?? "—"}% (${xirr.xirr_spread_pct && xirr.xirr_spread_pct >= 0 ? "+" : ""}${xirr.xirr_spread_pct ?? 0}% p.a.)`}
          accent="sky"
          icon={<Calculator className="h-4 w-4" />}
        />
        <KpiCard
          label="Risk-Adjusted (Sharpe / Alpha)"
          value={`${pm.sharpe?.toFixed(2) ?? "—"} Sharpe`}
          subtext={`Bench Sharpe: ${pm.benchmark_sharpe?.toFixed(2) ?? "—"} | Alpha: ${pm.jensen_alpha_pct !== null && pm.jensen_alpha_pct >= 0 ? "+" : ""}${pm.jensen_alpha_pct?.toFixed(2) ?? "—"}% | Beta: ${pm.beta?.toFixed(2) ?? "—"}`}
          accent="violet"
          icon={<Activity className="h-4 w-4" />}
        />
        <KpiCard
          label="Max Drawdown & Capture"
          value={`${pm.max_drawdown_pct?.toFixed(2) ?? "—"}%`}
          subtext={`Bench MDD: ${pm.benchmark_max_drawdown_pct?.toFixed(2) ?? "—"}% | Up/Down: ${pm.up_capture_pct?.toFixed(0) ?? "—"}% / ${pm.down_capture_pct?.toFixed(0) ?? "—"}%`}
          accent="rose"
        />
      </div>

      {/* Interactive XIRR Simulator */}
      <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
        <div className="flex flex-col gap-3 xl:flex-row xl:items-center xl:justify-between">
          <div>
            <h3 className="text-sm font-semibold text-slate-100">
              Rupee Cashflow & XIRR Counterfactual vs {benchmark_name}
            </h3>
            <p className="mt-0.5 text-xs text-slate-400">
              Invests the exact same rupees on exact historical AMFI NAV dates into your portfolio vs the benchmark.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2.5 text-xs">
            <div className="inline-flex rounded-lg border border-slate-700 bg-slate-950 p-0.5">
              {(["sip", "lump_sum"] as const).map((m) => (
                <button
                  key={m}
                  type="button"
                  onClick={() => onParamsChange({ sip_mode: m })}
                  className={`whitespace-nowrap rounded-md px-2.5 py-1 font-medium transition ${
                    params.sip_mode === m
                      ? "bg-emerald-500 text-slate-950"
                      : "text-slate-400 hover:text-slate-200"
                  }`}
                >
                  {m === "sip" ? "Monthly SIP" : "Lump Sum"}
                </button>
              ))}
            </div>
            <label className="flex items-center gap-1.5 whitespace-nowrap text-slate-300">
              ₹:
              <input
                type="number"
                min={1000}
                step={5000}
                value={params.sip_amount_inr}
                onChange={(e) =>
                  onParamsChange({ sip_amount_inr: Math.max(1000, Number(e.target.value) || 25000) })
                }
                className="w-24 rounded-lg border border-slate-700 bg-slate-950 px-2 py-1 font-mono text-slate-100"
              />
            </label>
            <label className="flex items-center gap-1.5 whitespace-nowrap text-slate-300">
              Years:
              <select
                value={params.sip_years}
                onChange={(e) => onParamsChange({ sip_years: Number(e.target.value) })}
                className="rounded-lg border border-slate-700 bg-slate-950 px-2 py-1 font-mono text-slate-100"
              >
                {[1, 2, 3, 4, 5].map((y) => (
                  <option key={y} value={y}>
                    {y}Y
                  </option>
                ))}
              </select>
            </label>
            {params.sip_mode === "sip" && (
              <label className="flex items-center gap-1.5 whitespace-nowrap text-slate-300">
                Step-Up:
                <select
                  value={params.step_up_pct}
                  onChange={(e) => onParamsChange({ step_up_pct: Number(e.target.value) })}
                  className="rounded-lg border border-slate-700 bg-slate-950 px-2 py-1 font-mono text-slate-100"
                >
                  {[0, 5, 10, 15, 20].map((s) => (
                    <option key={s} value={s}>
                      {s}%
                    </option>
                  ))}
                </select>
              </label>
            )}
          </div>
        </div>

        <div className="mt-4 grid grid-cols-1 gap-6 lg:grid-cols-12">
          <div className="grid grid-cols-2 gap-3 lg:col-span-4">
            <div className="rounded-lg border border-slate-800 bg-slate-950/70 p-3">
              <div className="text-[11px] text-slate-400">Total Invested</div>
              <div className="mt-1 font-mono text-base font-semibold text-slate-100">
                {formatInr(xirr.total_invested_inr || 0)}
              </div>
              <div className="mt-0.5 text-[10px] text-slate-500">{cfLabel}</div>
            </div>
            <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/5 p-3">
              <div className="text-[11px] text-emerald-300">Portfolio Value</div>
              <div className="mt-1 font-mono text-base font-semibold text-emerald-400">
                {formatInr(xirr.portfolio_value_inr || 0)}
              </div>
              <div className="mt-0.5 font-mono text-[11px] text-emerald-300">
                XIRR: {xirr.portfolio_xirr_pct?.toFixed(2) ?? "—"}%
              </div>
            </div>
            <div className="rounded-lg border border-slate-800 bg-slate-950/70 p-3">
              <div className="text-[11px] text-slate-400">Benchmark Value</div>
              <div className="mt-1 font-mono text-base font-semibold text-slate-200">
                {formatInr(xirr.benchmark_value_inr || 0)}
              </div>
              <div className="mt-0.5 font-mono text-[11px] text-slate-400">
                XIRR: {xirr.benchmark_xirr_pct?.toFixed(2) ?? "—"}%
              </div>
            </div>
            <div className="rounded-lg border border-sky-500/30 bg-sky-500/5 p-3">
              <div className="text-[11px] text-sky-300">Net Rupee Alpha</div>
              <div
                className={`mt-1 font-mono text-base font-semibold ${
                  (xirr.wealth_alpha_inr || 0) >= 0 ? "text-sky-400" : "text-rose-400"
                }`}
              >
                {(xirr.wealth_alpha_inr || 0) >= 0 ? "+" : ""}
                {formatInr(xirr.wealth_alpha_inr || 0)}
              </div>
              <div className="mt-0.5 font-mono text-[11px] text-slate-400">
                Spread: {(xirr.xirr_spread_pct || 0) >= 0 ? "+" : ""}
                {xirr.xirr_spread_pct?.toFixed(2) ?? "—"}% p.a.
              </div>
            </div>
          </div>

          <div className="h-56 lg:col-span-8">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={xirr.timeline}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="date" tick={{ fill: "#94a3b8", fontSize: 10 }} minTickGap={40} />
                <YAxis
                  tick={{ fill: "#94a3b8", fontSize: 10 }}
                  tickFormatter={(v) =>
                    Number(v) >= 100000
                      ? `₹${(Number(v) / 100000).toFixed(1)}L`
                      : `₹${(Number(v) / 1000).toFixed(0)}k`
                  }
                />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#0f172a",
                    borderColor: "#334155",
                    borderRadius: "8px",
                    fontSize: "12px",
                  }}
                  formatter={(val) => formatInr(Number(val))}
                />
                <Legend wrapperStyle={{ fontSize: "11px" }} />
                <Area
                  type="monotone"
                  dataKey="portfolio_value_inr"
                  name="10-Fund Portfolio"
                  stroke="#10b981"
                  fill="#10b981"
                  fillOpacity={0.18}
                  strokeWidth={2}
                />
                <Area
                  type="monotone"
                  dataKey="benchmark_value_inr"
                  name="Benchmark Counterfactual"
                  stroke="#38bdf8"
                  fill="#38bdf8"
                  fillOpacity={0.08}
                  strokeWidth={2}
                />
                <Line
                  type="monotone"
                  dataKey="invested_inr"
                  name="Capital Invested"
                  stroke="#64748b"
                  strokeDasharray="4 4"
                  dot={false}
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Growth + Drawdown + Rolling Returns */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="space-y-4 rounded-xl border border-slate-800 bg-slate-900/70 p-5">
          <div>
            <h3 className="text-sm font-semibold text-slate-100">
              Cumulative Wealth Index (Base = 100)
            </h3>
            <p className="mt-0.5 text-xs text-slate-400">
              {performance.nav_date_range[0]} to {performance.nav_date_range[1]} (annual calendar rebalancing)
            </p>
            <div className="mt-3 h-48">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={performance.growth_curve}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                  <XAxis dataKey="date" tick={{ fill: "#94a3b8", fontSize: 10 }} minTickGap={45} />
                  <YAxis tick={{ fill: "#94a3b8", fontSize: 10 }} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "#0f172a",
                      borderColor: "#334155",
                      borderRadius: "8px",
                      fontSize: "12px",
                    }}
                  />
                  <Legend wrapperStyle={{ fontSize: "11px" }} />
                  <Line
                    type="monotone"
                    dataKey="portfolio"
                    name="Portfolio (Base 100)"
                    stroke="#10b981"
                    dot={false}
                    strokeWidth={2}
                  />
                  <Line
                    type="monotone"
                    dataKey="benchmark"
                    name="Benchmark (Base 100)"
                    stroke="#94a3b8"
                    dot={false}
                    strokeWidth={1.8}
                  />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="border-t border-slate-800 pt-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h4 className="text-xs font-semibold text-slate-200">
                Underwater Drawdown (% Below Peak)
              </h4>
              {pm.max_drawdown_peak && pm.max_drawdown_trough && (
                <span className="font-mono text-[10px] text-rose-300">
                  Peak {pm.max_drawdown_peak} → Trough {pm.max_drawdown_trough}
                </span>
              )}
            </div>
            <div className="mt-2 h-40">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={performance.growth_curve}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                  <XAxis dataKey="date" tick={{ fill: "#94a3b8", fontSize: 10 }} minTickGap={45} />
                  <YAxis tick={{ fill: "#94a3b8", fontSize: 10 }} unit="%" />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "#0f172a",
                      borderColor: "#334155",
                      borderRadius: "8px",
                      fontSize: "12px",
                    }}
                    formatter={(v) => `${Number(v).toFixed(2)}%`}
                  />
                  <Legend wrapperStyle={{ fontSize: "11px" }} />
                  <Area
                    type="monotone"
                    dataKey="portfolio_dd_pct"
                    name="Portfolio Drawdown"
                    stroke="#f43f5e"
                    fill="#f43f5e"
                    fillOpacity={0.22}
                  />
                  <Line
                    type="monotone"
                    dataKey="benchmark_dd_pct"
                    name="Benchmark Drawdown"
                    stroke="#94a3b8"
                    dot={false}
                    strokeDasharray="3 3"
                  />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>

        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
          <div className="flex items-center justify-between gap-2">
            <div>
              <h3 className="text-sm font-semibold text-slate-100">
                Rolling CAGR Consistency vs Benchmark (% p.a.)
              </h3>
              <p className="mt-0.5 text-xs text-slate-400">
                Beat Rate:{" "}
                <span className="font-mono font-semibold text-emerald-400">
                  {rollingData.beat_rate?.toFixed(1) ?? "—"}%
                </span>{" "}
                of periods · Avg Alpha:{" "}
                <span className="font-mono font-semibold text-sky-400">
                  {(rollingData.avg_alpha_pct ?? 0) >= 0 ? "+" : ""}
                  {rollingData.avg_alpha_pct?.toFixed(2) ?? "—"}%
                </span>
              </p>
            </div>
            <div className="inline-flex rounded-lg border border-slate-700 bg-slate-950 p-0.5 text-xs">
              {(["1y", "3y"] as const).map((w) => (
                <button
                  key={w}
                  type="button"
                  onClick={() => setRollWindow(w)}
                  className={`rounded-md px-2.5 py-1 font-mono ${
                    rollWindow === w ? "bg-sky-500 font-semibold text-slate-950" : "text-slate-400"
                  }`}
                >
                  {w.toUpperCase()}
                </button>
              ))}
            </div>
          </div>

          <div className="mt-4 h-96">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={rollingData.points}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="date" tick={{ fill: "#94a3b8", fontSize: 10 }} minTickGap={35} />
                <YAxis tick={{ fill: "#94a3b8", fontSize: 10 }} unit="%" />
                <ReferenceLine y={0} stroke="#475569" strokeDasharray="3 3" />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#0f172a",
                    borderColor: "#334155",
                    borderRadius: "8px",
                    fontSize: "12px",
                  }}
                  formatter={(v) => `${Number(v).toFixed(2)}% p.a.`}
                />
                <Legend wrapperStyle={{ fontSize: "11px" }} />
                <Line
                  type="monotone"
                  dataKey="portfolio_pct"
                  name="Portfolio Rolling CAGR"
                  stroke="#10b981"
                  dot={false}
                  strokeWidth={2}
                />
                <Line
                  type="monotone"
                  dataKey="benchmark_pct"
                  name="Benchmark Rolling CAGR"
                  stroke="#f59e0b"
                  dot={false}
                  strokeWidth={1.8}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Per-Fund Scorecard Table */}
      <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
        <h3 className="text-sm font-semibold text-slate-100">
          Individual Fund Return & Risk Scorecard (Direct Plan Growth)
        </h3>
        <div className="mt-3 overflow-x-auto rounded-lg border border-slate-800">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-950 text-slate-400">
              <tr>
                <th className="whitespace-nowrap px-3 py-2.5">Scheme</th>
                <th className="whitespace-nowrap px-3 py-2.5">Category</th>
                <th className="whitespace-nowrap px-3 py-2.5 text-right">Wt %</th>
                <th className="whitespace-nowrap px-3 py-2.5 text-right">TER %</th>
                <th className="whitespace-nowrap px-3 py-2.5 text-right">1Y %</th>
                <th className="whitespace-nowrap px-3 py-2.5 text-right">3Y %</th>
                <th className="whitespace-nowrap px-3 py-2.5 text-right">5Y %</th>
                <th className="whitespace-nowrap px-3 py-2.5 text-right">Sharpe</th>
                <th className="whitespace-nowrap px-3 py-2.5 text-right">Alpha %</th>
                <th className="whitespace-nowrap px-3 py-2.5 text-right">Beta</th>
                <th className="whitespace-nowrap px-3 py-2.5 text-right">Max DD %</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/70">
              {performance.per_fund_metrics.map((f) => (
                <tr key={f.fund_id} className="hover:bg-slate-800/40">
                  <td className="whitespace-nowrap px-3 py-2 font-medium text-slate-100">
                    {f.scheme_name}
                  </td>
                  <td className="whitespace-nowrap px-3 py-2 text-slate-400">{f.category}</td>
                  <td className="px-3 py-2 text-right font-mono text-slate-200">
                    {f.weight_pct.toFixed(1)}%
                  </td>
                  <td className="px-3 py-2 text-right font-mono text-slate-300">
                    {f.expense_ratio_pct.toFixed(2)}%
                  </td>
                  <td className="px-3 py-2 text-right font-mono text-slate-200">
                    {f.cagr_1y_pct?.toFixed(1) ?? "—"}%
                  </td>
                  <td className="px-3 py-2 text-right font-mono text-slate-200">
                    {f.cagr_3y_pct?.toFixed(1) ?? "—"}%
                  </td>
                  <td className="px-3 py-2 text-right font-mono font-semibold text-emerald-400">
                    {f.cagr_5y_pct?.toFixed(1) ?? "—"}%
                  </td>
                  <td className="px-3 py-2 text-right font-mono text-sky-400">
                    {f.sharpe?.toFixed(2) ?? "—"}
                  </td>
                  <td
                    className={`px-3 py-2 text-right font-mono ${
                      (f.jensen_alpha_pct ?? 0) >= 0 ? "text-emerald-400" : "text-rose-400"
                    }`}
                  >
                    {f.jensen_alpha_pct !== null && f.jensen_alpha_pct >= 0 ? "+" : ""}
                    {f.jensen_alpha_pct?.toFixed(1) ?? "—"}%
                  </td>
                  <td className="px-3 py-2 text-right font-mono text-slate-300">
                    {f.beta?.toFixed(2) ?? "—"}
                  </td>
                  <td className="px-3 py-2 text-right font-mono text-rose-400">
                    {f.max_drawdown_pct?.toFixed(1) ?? "—"}%
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
