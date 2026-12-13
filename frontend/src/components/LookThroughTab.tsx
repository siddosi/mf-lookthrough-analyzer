"use client";

import { useMemo, useState } from "react";
import {
  Bar,
  BarChart,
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
import { AlertTriangle, Layers, Search, ShieldAlert, TrendingDown, Wallet } from "lucide-react";
import type { AnalyzeResponse, CombinedStock } from "@/lib/types";
import { KpiCard } from "./KpiCard";

const MCAP_COLORS: Record<string, string> = {
  "Large Cap": "#10b981",
  "Mid Cap": "#38bdf8",
  "Small Cap": "#f59e0b",
  International: "#a78bfa",
  "Debt & Cash": "#64748b",
};

function formatInr(val: number): string {
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 0,
  }).format(val);
}

const CORPUS_PRESETS = [
  { label: "₹5L", value: 500000 },
  { label: "₹10L", value: 1000000 },
  { label: "₹25L", value: 2500000 },
  { label: "₹50L", value: 5000000 },
  { label: "₹1Cr", value: 10000000 },
];

export function LookThroughTab({
  data,
  corpusInr,
  onCorpusChange,
}: {
  data: AnalyzeResponse;
  corpusInr: number;
  onCorpusChange: (val: number) => void;
}) {
  const { lookthrough, stress_scenarios, benchmark_id } = data;
  const [search, setSearch] = useState("");
  const [mcapFilter, setMcapFilter] = useState<string>("ALL");
  const [visibleLimit, setVisibleLimit] = useState<number>(50);
  const [selectedStock, setSelectedStock] = useState<CombinedStock | null>(
    lookthrough.stocks[0] ?? null
  );

  const filteredStocks = useMemo(() => {
    const q = search.trim().toLowerCase();
    return lookthrough.stocks.filter((s) => {
      if (mcapFilter !== "ALL" && s.market_cap !== mcapFilter) return false;
      if (!q) return true;
      return (
        s.name.toLowerCase().includes(q) ||
        s.isin.toLowerCase().includes(q) ||
        s.sector.toLowerCase().includes(q)
      );
    });
  }, [lookthrough.stocks, search, mcapFilter]);

  const sectorChartData = useMemo(
    () =>
      lookthrough.sectors
        .filter(
          (s) =>
            !s.sector.toLowerCase().includes("cash") &&
            !s.sector.toLowerCase().includes("reit")
        )
        .slice(0, 10),
    [lookthrough.sectors]
  );

  const topStock = lookthrough.stocks[0];
  const annualFeeInr = (corpusInr * lookthrough.weighted_expense_ratio_pct) / 100;
  const benchShort = benchmark_id === "nifty50" ? "Nifty 50" : "Nifty 500";
  const equityPct = lookthrough.total_equity_pct;

  return (
    <div className="space-y-6">
      {/* Corpus Sizing Bar */}
      <div className="flex flex-col gap-3 rounded-xl border border-slate-800 bg-slate-900/70 px-4 py-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex items-center gap-2.5 text-xs">
          <Wallet className="h-4 w-4 text-emerald-400" />
          <span className="font-medium text-slate-200">Portfolio Value for ₹ Look-Through:</span>
          <input
            type="number"
            min={10000}
            step={50000}
            value={corpusInr}
            onChange={(e) => onCorpusChange(Math.max(10000, Number(e.target.value) || 1000000))}
            className="w-32 rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1 font-mono text-xs font-semibold text-emerald-400 focus:border-emerald-500 focus:outline-none"
          />
        </div>
        <div className="flex flex-wrap items-center gap-1.5">
          {CORPUS_PRESETS.map((p) => (
            <button
              key={p.label}
              type="button"
              onClick={() => onCorpusChange(p.value)}
              className={`rounded-md px-2.5 py-1 font-mono text-[11px] transition ${
                corpusInr === p.value
                  ? "bg-emerald-500 font-semibold text-slate-950"
                  : "border border-slate-700 bg-slate-950 text-slate-300 hover:border-emerald-500/60"
              }`}
            >
              {p.label}
            </button>
          ))}
        </div>
      </div>

      {/* 4-Card Balanced KPI Row (2x2 on tablet, 4x1 on desktop) */}
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <KpiCard
          label="Effective Diversification"
          value={`${lookthrough.effective_number_of_stocks.toFixed(0)} stocks`}
          subtext={`From ${lookthrough.total_unique_stocks} raw holdings · Top 10 = ${lookthrough.top10_concentration_pct.toFixed(1)}%`}
          accent="sky"
          icon={<Layers className="h-4 w-4" />}
        />
        <KpiCard
          label="#1 Combined Holding"
          value={topStock ? `${topStock.combined_weight_pct.toFixed(2)}%` : "—"}
          subtext={
            topStock
              ? `${topStock.name} (${formatInr((topStock.combined_weight_pct / 100) * corpusInr)})`
              : ""
          }
          accent="emerald"
        />
        <KpiCard
          label="Annual Expense Ratio"
          value={`${lookthrough.weighted_expense_ratio_pct.toFixed(2)}%`}
          subtext={`${formatInr(annualFeeInr)}/yr on ${formatInr(corpusInr)} (Direct Plans)`}
          accent="violet"
        />
        <KpiCard
          label="Multi-Fund Overlap Stocks"
          value={String(lookthrough.stealth_heavyweights.length)}
          subtext={`Held by 5+ funds · Top 5 stocks = ${lookthrough.top5_concentration_pct.toFixed(1)}%`}
          accent="amber"
          icon={<AlertTriangle className="h-4 w-4" />}
        />
      </div>

      {/* Market Cap + Sector vs Benchmark */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5 lg:col-span-5">
          <div className="flex items-start justify-between gap-2">
            <div>
              <h3 className="text-sm font-semibold text-slate-100">
                Look-Through Market-Cap & Asset Mix
              </h3>
              <p className="mt-0.5 text-xs text-slate-400">
                True exposure after aggregating all {lookthrough.active_fund_count} funds
              </p>
            </div>
            <span className="rounded bg-slate-800 px-2 py-0.5 font-mono text-[10px] text-slate-300">
              Hover slice
            </span>
          </div>
          <div className="relative mt-3 h-56">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={lookthrough.market_cap}
                  dataKey="weight_pct"
                  nameKey="bucket"
                  innerRadius={58}
                  outerRadius={90}
                  paddingAngle={2}
                >
                  {lookthrough.market_cap.map((entry) => (
                    <Cell
                      key={entry.bucket}
                      fill={MCAP_COLORS[entry.bucket] || "#94a3b8"}
                    />
                  ))}
                </Pie>
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#0f172a",
                    borderColor: "#334155",
                    borderRadius: "8px",
                    fontSize: "12px",
                  }}
                  formatter={(v) => [
                    `${Number(v).toFixed(2)}% (${formatInr((Number(v) / 100) * corpusInr)})`,
                    "Exposure",
                  ]}
                />
              </PieChart>
            </ResponsiveContainer>
            <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center">
              <span className="font-mono text-lg font-bold text-slate-100">
                {equityPct.toFixed(1)}%
              </span>
              <span className="text-[10px] uppercase tracking-wider text-slate-400">
                Equity
              </span>
            </div>
          </div>
          <div className="mt-2 grid grid-cols-2 gap-2">
            {lookthrough.market_cap.map((m) => (
              <div
                key={m.bucket}
                className="flex items-center justify-between rounded-lg border border-slate-800/80 bg-slate-950/60 px-2.5 py-1.5 text-xs"
              >
                <span className="flex items-center gap-1.5 text-slate-300">
                  <span
                    className="h-2.5 w-2.5 shrink-0 rounded-full"
                    style={{ backgroundColor: MCAP_COLORS[m.bucket] || "#94a3b8" }}
                  />
                  <span className="truncate">{m.bucket}</span>
                </span>
                <span className="font-mono font-semibold text-slate-100">
                  {m.weight_pct.toFixed(1)}%
                </span>
              </div>
            ))}
          </div>
        </div>

        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5 lg:col-span-7">
          <div>
            <h3 className="text-sm font-semibold text-slate-100">
              Equity Sector Exposure vs {benchShort} Constituent Breadth (%)
            </h3>
            <p className="mt-0.5 text-xs text-slate-400">
              Highlights active sector overweights and underweights across your combined holdings
            </p>
          </div>
          <div className="mt-3 h-76">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={sectorChartData}
                layout="vertical"
                margin={{ top: 4, right: 18, left: 10, bottom: 4 }}
              >
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis
                  type="number"
                  tick={{ fill: "#94a3b8", fontSize: 11 }}
                  unit="%"
                />
                <YAxis
                  type="category"
                  dataKey="sector"
                  width={165}
                  tick={{ fill: "#cbd5e1", fontSize: 11 }}
                />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#0f172a",
                    borderColor: "#334155",
                    borderRadius: "8px",
                    fontSize: "12px",
                  }}
                  formatter={(val) => `${Number(val).toFixed(2)}%`}
                />
                <Legend wrapperStyle={{ fontSize: "11px" }} />
                <Bar
                  dataKey="portfolio_pct"
                  name="Your Portfolio"
                  fill="#10b981"
                  radius={[0, 4, 4, 0]}
                />
                <Bar
                  dataKey="benchmark_pct"
                  name={`${benchShort} Sector Breadth`}
                  fill="#475569"
                  radius={[0, 4, 4, 0]}
                />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Combined Stock Exposure Table + Attribution + Stress */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5 lg:col-span-8">
          <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <h3 className="text-sm font-semibold text-slate-100">
                Combined Stock-Wise Exposure ({filteredStocks.length} equities)
              </h3>
              <p className="text-xs text-slate-400">
                Click any row to inspect which mutual funds drive that holding
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <div className="relative">
                <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-slate-400" />
                <input
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="Search stock, ISIN, sector..."
                  className="w-52 rounded-lg border border-slate-700 bg-slate-950 py-1.5 pl-8 pr-3 text-xs text-slate-100 placeholder:text-slate-500 focus:border-emerald-500 focus:outline-none"
                />
              </div>
              <select
                value={mcapFilter}
                onChange={(e) => {
                  setMcapFilter(e.target.value);
                  setVisibleLimit(50);
                }}
                className="rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-xs text-slate-200 focus:border-emerald-500 focus:outline-none"
              >
                <option value="ALL">All Caps</option>
                <option value="Large Cap">Large Cap</option>
                <option value="Mid Cap">Mid Cap</option>
                <option value="Small Cap">Small Cap</option>
                <option value="International">International</option>
              </select>
            </div>
          </div>

          <div className="mt-4 max-h-96 overflow-auto rounded-lg border border-slate-800">
            <table className="w-full text-left text-xs">
              <thead className="sticky top-0 bg-slate-950 text-slate-400">
                <tr>
                  <th className="px-2.5 py-2.5 font-medium">#</th>
                  <th className="px-2.5 py-2.5 font-medium">Stock / ISIN</th>
                  <th className="hidden px-2.5 py-2.5 font-medium sm:table-cell">Sector</th>
                  <th className="px-2.5 py-2.5 font-medium">Cap</th>
                  <th className="px-2.5 py-2.5 text-right font-medium">Funds</th>
                  <th className="px-2.5 py-2.5 text-right font-medium">Weight</th>
                  <th className="px-2.5 py-2.5 text-right font-medium">₹ Value</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/70">
                {filteredStocks.slice(0, visibleLimit).map((s, idx) => {
                  const isSelected =
                    selectedStock?.isin === s.isin && selectedStock?.name === s.name;
                  const valInr = (s.combined_weight_pct / 100) * corpusInr;
                  return (
                    <tr
                      key={`${s.isin}-${s.name}`}
                      onClick={() => setSelectedStock(s)}
                      className={`cursor-pointer transition-colors hover:bg-slate-800/60 ${
                        isSelected ? "bg-emerald-500/10" : ""
                      }`}
                    >
                      <td className="px-2.5 py-2 font-mono text-slate-500">{idx + 1}</td>
                      <td className="px-2.5 py-2">
                        <div className="font-medium text-slate-100">{s.name}</div>
                        <div className="font-mono text-[10px] text-slate-500">{s.isin}</div>
                      </td>
                      <td className="hidden px-2.5 py-2 text-slate-300 sm:table-cell">
                        {s.sector}
                      </td>
                      <td className="px-2.5 py-2">
                        <span className="whitespace-nowrap rounded bg-slate-800 px-1.5 py-0.5 text-[10px] text-slate-300">
                          {s.market_cap}
                        </span>
                      </td>
                      <td className="px-2.5 py-2 text-right font-mono text-slate-300">
                        {s.fund_count}
                      </td>
                      <td className="px-2.5 py-2 text-right font-mono font-semibold text-emerald-400">
                        {s.combined_weight_pct.toFixed(2)}%
                      </td>
                      <td className="px-2.5 py-2 text-right font-mono text-slate-200">
                        {formatInr(valInr)}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          <div className="mt-2.5 flex items-center justify-between text-xs text-slate-400">
            <span>
              Showing {Math.min(visibleLimit, filteredStocks.length)} of {filteredStocks.length} equities
            </span>
            {filteredStocks.length > visibleLimit && (
              <div className="flex gap-2">
                <button
                  type="button"
                  onClick={() => setVisibleLimit((v) => v + 100)}
                  className="rounded border border-slate-700 bg-slate-950 px-2.5 py-1 text-slate-200 hover:border-emerald-500"
                >
                  Load +100
                </button>
                <button
                  type="button"
                  onClick={() => setVisibleLimit(filteredStocks.length)}
                  className="rounded border border-slate-700 bg-slate-950 px-2.5 py-1 text-emerald-400 hover:border-emerald-500"
                >
                  Show All
                </button>
              </div>
            )}
          </div>
        </div>

        {/* Drilldown + Stress Tests */}
        <div className="space-y-4 lg:col-span-4">
          <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
            <h4 className="text-xs font-semibold uppercase tracking-wider text-emerald-400">
              Fund Attribution Drilldown
            </h4>
            {selectedStock ? (
              <div className="mt-2 space-y-3">
                <div>
                  <div className="text-sm font-semibold text-slate-100">
                    {selectedStock.name}
                  </div>
                  <div className="font-mono text-xs text-slate-400">
                    {selectedStock.isin} · {selectedStock.combined_weight_pct.toFixed(2)}% (
                    {formatInr((selectedStock.combined_weight_pct / 100) * corpusInr)})
                  </div>
                </div>
                <div className="space-y-2">
                  {selectedStock.contributors.map((c) => (
                    <div
                      key={c.fund_id}
                      className="rounded-lg border border-slate-800 bg-slate-950/70 px-3 py-2 text-xs"
                    >
                      <div className="flex items-center justify-between">
                        <span className="font-medium text-slate-200">{c.scheme_name}</span>
                        <span className="font-mono font-semibold text-emerald-400">
                          +{c.contribution_pct.toFixed(2)}%
                        </span>
                      </div>
                      <div className="mt-0.5 text-[11px] text-slate-400">
                        {c.stock_in_fund_pct.toFixed(2)}% inside fund × {c.fund_weight_pct.toFixed(1)}% weight
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            ) : (
              <p className="mt-2 text-xs text-slate-400">Select a stock to inspect attribution.</p>
            )}
          </div>

          <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
            <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-amber-400">
              <ShieldAlert className="h-4 w-4" />
              Look-Through Stress Tests
            </div>
            <div className="mt-3 space-y-2.5">
              {stress_scenarios.map((sc) => {
                const rupeeImpact = (sc.estimated_portfolio_impact_pct / 100) * corpusInr;
                return (
                  <div
                    key={sc.id}
                    className="rounded-lg border border-slate-800 bg-slate-950/70 p-3"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-medium text-slate-200">{sc.title}</span>
                      <span
                        className={`inline-flex items-center gap-1 whitespace-nowrap font-mono text-xs font-semibold ${
                          sc.estimated_portfolio_impact_pct < 0
                            ? "text-rose-400"
                            : "text-emerald-400"
                        }`}
                      >
                        {sc.estimated_portfolio_impact_pct < 0 && (
                          <TrendingDown className="h-3 w-3" />
                        )}
                        {sc.estimated_portfolio_impact_pct > 0 ? "+" : ""}
                        {sc.estimated_portfolio_impact_pct.toFixed(2)}%
                      </span>
                    </div>
                    <div className="mt-0.5 font-mono text-[11px] text-slate-300">
                      Est. Impact: {rupeeImpact >= 0 ? "+" : ""}
                      {formatInr(rupeeImpact)}
                    </div>
                    <p className="mt-1 text-[11px] text-slate-400">{sc.description}</p>
                  </div>
                );
              })}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
