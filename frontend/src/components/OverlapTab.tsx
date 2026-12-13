"use client";

import { useState } from "react";
import { ArrowRight, CheckCircle2, Info, Sparkles } from "lucide-react";
import type { AnalyzeResponse, OverlapPair } from "@/lib/types";
import { KpiCard } from "./KpiCard";

function cellColor(val: number, isDiag: boolean): string {
  if (isDiag) return "bg-slate-800/80 text-slate-400";
  if (val >= 40) return "bg-rose-500/35 text-rose-200 border-rose-500/40";
  if (val >= 25) return "bg-amber-500/30 text-amber-200 border-amber-500/30";
  if (val >= 12) return "bg-sky-500/20 text-sky-200";
  return "bg-slate-900/80 text-slate-400";
}

const COMPACT_CODES: Record<string, string> = {
  ppfas_flexi: "PPFAS",
  sbi_large: "SBI LC",
  axis_large: "Axis LC",
  icici_value: "ICICI Val",
  mirae_large_mid: "Mirae",
  hdfc_mid: "HDFC Mid",
  kotak_mid: "Kotak Mid",
  motilal_mid: "Motilal",
  nippon_small: "Nippon SC",
  quant_small: "Quant SC",
};

function formatInr(val: number): string {
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 0,
  }).format(val);
}

export function OverlapTab({
  data,
  corpusInr,
  targetFunds,
  onTargetFundsChange,
  onApplyConsolidated,
}: {
  data: AnalyzeResponse;
  corpusInr: number;
  targetFunds: number;
  onTargetFundsChange: (k: number) => void;
  onApplyConsolidated: (newWeights: Record<string, number>) => void;
}) {
  const { overlap, consolidation } = data;
  const [selectedPair, setSelectedPair] = useState<OverlapPair | null>(
    overlap.all_pairs[0] ?? null
  );

  const shortLabel = (fundId: string, name: string) =>
    COMPACT_CODES[fundId] || name.split(" ").slice(0, 2).join(" ");

  const selectCell = (i: number, j: number) => {
    if (i === j) return;
    const fidA = overlap.funds[i].fund_id;
    const fidB = overlap.funds[j].fund_id;
    const match = overlap.all_pairs.find(
      (p) =>
        (p.fund_a_id === fidA && p.fund_b_id === fidB) ||
        (p.fund_a_id === fidB && p.fund_b_id === fidA)
    );
    if (match) setSelectedPair(match);
  };

  const annualSavingsInr =
    ((consolidation.current_weighted_ter_pct - consolidation.optimized_weighted_ter_pct) / 100) *
    corpusInr;

  return (
    <div className="space-y-6">
      {/* 4 Balanced KPIs */}
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <KpiCard
          label="Avg Portfolio Overlap"
          value={`${overlap.avg_weighted_overlap_pct.toFixed(1)}%`}
          subtext="Allocation-weighted across all active fund pairs"
          accent="amber"
        />
        <KpiCard
          label="Most Redundant Pair"
          value={
            overlap.all_pairs[0] ? `${overlap.all_pairs[0].overlap_pct.toFixed(1)}%` : "—"
          }
          subtext={
            overlap.all_pairs[0]
              ? `${shortLabel(overlap.all_pairs[0].fund_a_id, overlap.all_pairs[0].fund_a_name)} ↔ ${shortLabel(overlap.all_pairs[0].fund_b_id, overlap.all_pairs[0].fund_b_name)}`
              : ""
          }
          accent="rose"
        />
        <KpiCard
          label={`${consolidation.target_fund_count}-Fund Portfolio Match`}
          value={`${consolidation.exposure_retention_cosine_pct.toFixed(1)}%`}
          subtext={`Stock & cap-mix preserved from ${consolidation.original_fund_count} funds`}
          accent="emerald"
        />
        <KpiCard
          label="Annual Expense Change"
          value={`${consolidation.ter_savings_bps >= 0 ? "-" : "+"}${Math.abs(consolidation.ter_savings_bps).toFixed(1)} bps`}
          subtext={`${formatInr(Math.abs(annualSavingsInr))}/yr on ${formatInr(corpusInr)} (${consolidation.current_weighted_ter_pct}% → ${consolidation.optimized_weighted_ter_pct}%)`}
          accent="sky"
        />
      </div>

      {/* Heatmap + Pair Drilldown */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5 lg:col-span-8">
          <h3 className="text-sm font-semibold text-slate-100">
            Pairwise Holdings Overlap Matrix (%)
          </h3>
          <p className="mt-0.5 text-xs text-slate-400">
            Percentage of identical underlying stock weights shared between two funds. Click any cell to inspect overlapping stocks.
          </p>

          <div className="mt-4 overflow-x-auto">
            <table className="w-full table-fixed border-collapse text-[11px]">
              <thead>
                <tr>
                  <th className="w-24 p-1 text-left text-slate-400">Fund</th>
                  {overlap.funds.map((f) => (
                    <th
                      key={f.fund_id}
                      className="p-1 text-center font-medium text-slate-300"
                      title={f.scheme_name}
                    >
                      <div className="truncate">{shortLabel(f.fund_id, f.scheme_name)}</div>
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {overlap.funds.map((rowFund, i) => (
                  <tr key={rowFund.fund_id}>
                    <td
                      className="truncate p-1 font-medium text-slate-200"
                      title={rowFund.scheme_name}
                    >
                      {shortLabel(rowFund.fund_id, rowFund.scheme_name)}
                    </td>
                    {overlap.overlap_matrix_pct[i].map((val, j) => (
                      <td key={j} className="p-0.5">
                        <button
                          type="button"
                          disabled={i === j}
                          onClick={() => selectCell(i, j)}
                          className={`w-full rounded py-2 text-center font-mono transition-transform hover:scale-105 ${cellColor(
                            val,
                            i === j
                          )}`}
                        >
                          {i === j ? "—" : `${val.toFixed(0)}%`}
                        </button>
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        {/* Pair Drilldown */}
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5 lg:col-span-4">
          <h3 className="text-sm font-semibold text-slate-100">Pairwise Overlap Breakdown</h3>
          {selectedPair ? (
            <div className="mt-3 space-y-3">
              <div className="rounded-lg border border-slate-800 bg-slate-950/70 p-3">
                <div className="text-xs font-medium text-slate-200">
                  {selectedPair.fund_a_name}
                </div>
                <div className="my-1 text-[11px] text-slate-500">vs</div>
                <div className="text-xs font-medium text-slate-200">
                  {selectedPair.fund_b_name}
                </div>
                <div className="mt-3 grid grid-cols-3 gap-2 border-t border-slate-800 pt-2 text-center">
                  <div>
                    <div className="text-[10px] text-slate-400">Weight Overlap</div>
                    <div className="font-mono text-sm font-semibold text-amber-400">
                      {selectedPair.overlap_pct.toFixed(1)}%
                    </div>
                  </div>
                  <div>
                    <div className="text-[10px] text-slate-400">Shared Stocks</div>
                    <div className="font-mono text-sm font-semibold text-slate-100">
                      {selectedPair.shared_stock_count}
                    </div>
                  </div>
                  <div>
                    <div className="text-[10px] text-slate-400">Style Match</div>
                    <div className="font-mono text-sm font-semibold text-sky-400">
                      {selectedPair.cosine_pct.toFixed(1)}%
                    </div>
                  </div>
                </div>
              </div>

              <div className="space-y-1.5">
                <div className="text-xs font-medium text-slate-400">
                  Top Overlapping Holdings
                </div>
                {selectedPair.top_shared_stocks.map((st) => (
                  <div
                    key={st.isin}
                    className="flex items-center justify-between rounded border border-slate-800/80 bg-slate-950/50 px-2.5 py-1.5 text-xs"
                  >
                    <div>
                      <div className="text-slate-200">{st.name}</div>
                      <div className="text-[10px] text-slate-500">
                        {st.fund_a_pct.toFixed(1)}% vs {st.fund_b_pct.toFixed(1)}%
                      </div>
                    </div>
                    <span className="font-mono font-semibold text-emerald-400">
                      {st.overlap_pct.toFixed(2)}%
                    </span>
                  </div>
                ))}
              </div>
            </div>
          ) : (
            <p className="mt-3 text-xs text-slate-400">Select a pair in the matrix.</p>
          )}
        </div>
      </div>

      {/* Portfolio Simplifier */}
      <div className="rounded-xl border border-emerald-500/30 bg-slate-900/80 p-5">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <div className="flex items-center gap-2 text-sm font-semibold text-emerald-400">
              <Sparkles className="h-4 w-4" />
              Portfolio Simplifier (Cut Overlap While Keeping Cap & Stock Balance)
            </div>
            <p className="mt-0.5 text-xs text-slate-400">
              Finds the optimal subset of funds that preserves your Large, Mid, Small & stock exposure with minimal clutter.
            </p>
          </div>
          <div className="flex items-center gap-3">
            <label className="text-xs text-slate-300">
              Target Funds:
              <select
                value={targetFunds}
                onChange={(e) => onTargetFundsChange(Number(e.target.value))}
                className="ml-2 rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1.5 font-mono text-xs text-slate-100"
              >
                {[3, 4, 5, 6, 7].map((k) => (
                  <option key={k} value={k}>
                    {k} funds
                  </option>
                ))}
              </select>
            </label>
            <button
              type="button"
              onClick={() => {
                const nextWeights: Record<string, number> = {};
                overlap.funds.forEach((f) => {
                  nextWeights[f.fund_id] = 0;
                });
                consolidation.recommended_funds.forEach((r) => {
                  nextWeights[r.fund_id] = r.recommended_weight_pct;
                });
                onApplyConsolidated(nextWeights);
              }}
              className="inline-flex items-center gap-1.5 whitespace-nowrap rounded-lg bg-emerald-500 px-3 py-1.5 text-xs font-semibold text-slate-950 transition hover:bg-emerald-400"
            >
              <CheckCircle2 className="h-3.5 w-3.5" />
              Apply {targetFunds}-Fund Portfolio
            </button>
          </div>
        </div>

        <div className="mt-4 grid grid-cols-1 gap-4 lg:grid-cols-2">
          <div className="space-y-2">
            <div className="text-xs font-medium uppercase tracking-wider text-slate-400">
              Recommended Core Allocation
            </div>
            {consolidation.recommended_funds.map((r) => (
              <div
                key={r.fund_id}
                className="flex items-center justify-between rounded-lg border border-slate-800 bg-slate-950/70 px-3 py-2 text-xs"
              >
                <div>
                  <div className="font-medium text-slate-100">{r.scheme_name}</div>
                  <div className="text-[11px] text-slate-400">
                    {r.category} · TER {r.expense_ratio_pct.toFixed(2)}%
                  </div>
                </div>
                <div className="flex items-center gap-2 font-mono">
                  <span className="text-slate-500">{r.current_weight_pct.toFixed(0)}%</span>
                  <ArrowRight className="h-3 w-3 text-slate-500" />
                  <span className="font-semibold text-emerald-400">
                    {r.recommended_weight_pct.toFixed(1)}%
                  </span>
                </div>
              </div>
            ))}
          </div>

          <div className="space-y-2">
            <div className="text-xs font-medium uppercase tracking-wider text-slate-400">
              Redundant Funds to Merge / Redirect SIPs
            </div>
            {consolidation.dropped_funds.map((d) => (
              <div
                key={d.fund_id}
                className="flex items-center justify-between rounded-lg border border-slate-800/70 bg-slate-950/40 px-3 py-2 text-xs text-slate-400"
              >
                <div>
                  <div className="text-slate-300">{d.scheme_name}</div>
                  <div className="text-[11px] text-slate-500">{d.category}</div>
                </div>
                <span className="font-mono text-rose-400/90">
                  TER {d.expense_ratio_pct.toFixed(2)}%
                </span>
              </div>
            ))}
          </div>
        </div>

        <div className="mt-4 flex items-start gap-2 rounded-lg border border-amber-500/25 bg-amber-500/5 px-3 py-2 text-[11px] text-amber-200/90">
          <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-400" />
          <span>
            <strong>Tax & Exit-Load Practical Note:</strong> Before redeeming existing units in India, check 1-year exit loads (typically 1%) and Short-Term (20%) vs Long-Term (12.5% above ₹1.25L/FY) capital gains tax. Redirecting new monthly SIPs to the simplified 5-fund mix avoids unnecessary tax drag.
          </span>
        </div>
      </div>
    </div>
  );
}
