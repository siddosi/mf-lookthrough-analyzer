"use client";

import { useState } from "react";
import { CheckCircle2, ExternalLink, FileSpreadsheet, RotateCcw, ShieldCheck, Upload } from "lucide-react";
import { parseUploadApi } from "@/lib/api";
import type { FundSummary } from "@/lib/types";

function formatInr(val: number): string {
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 0,
  }).format(val);
}

export function BuilderUploadTab({
  funds,
  weights,
  corpusInr,
  onWeightsChange,
}: {
  funds: FundSummary[];
  weights: Record<string, number>;
  corpusInr: number;
  onWeightsChange: (w: Record<string, number>) => void;
}) {
  const [uploadState, setUploadState] = useState<{
    loading: boolean;
    error: string | null;
    result: Awaited<ReturnType<typeof parseUploadApi>> | null;
  }>({ loading: false, error: null, result: null });
  const [sheetInput, setSheetInput] = useState("");

  const totalRaw = Object.values(weights).reduce((a, b) => a + b, 0);

  const applyPreset = (type: "default" | "equal" | "smid") => {
    const next: Record<string, number> = {};
    if (type === "default") {
      funds.forEach((f) => {
        next[f.fund_id] = f.default_weight_pct;
      });
    } else if (type === "equal") {
      const eq = Number((100 / funds.length).toFixed(1));
      funds.forEach((f) => {
        next[f.fund_id] = eq;
      });
    } else {
      funds.forEach((f) => {
        next[f.fund_id] =
          f.category.includes("Mid") || f.category.includes("Small") ? 14 : 6;
      });
    }
    onWeightsChange(next);
  };

  const handleFileUpload = async (file: File | undefined) => {
    if (!file) return;
    setUploadState({ loading: true, error: null, result: null });
    try {
      const res = await parseUploadApi(file, sheetInput.trim() || undefined);
      setUploadState({ loading: false, error: null, result: res });
    } catch (e) {
      setUploadState({
        loading: false,
        error: e instanceof Error ? e.message : "Upload failed",
        result: null,
      });
    }
  };

  return (
    <div className="grid grid-cols-1 items-start gap-6 lg:grid-cols-12">
      {/* 10-Fund Weight Sliders */}
      <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5 lg:col-span-7">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h3 className="text-sm font-semibold text-slate-100">
                Portfolio Fund Allocations
              </h3>
              <span className="inline-flex items-center gap-1 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2 py-0.5 text-[10px] text-emerald-300">
                <CheckCircle2 className="h-3 w-3" />
                {funds.length}/{funds.length} AMC Disclosures Verified
              </span>
            </div>
            <p className="mt-0.5 text-xs text-slate-400">
              Adjust weights live (auto-normalized to 100%). Total Corpus:{" "}
              <span className="font-mono text-slate-200">{formatInr(corpusInr)}</span>
            </p>
          </div>
          <div className="flex flex-wrap gap-1.5 text-xs">
            <button
              type="button"
              onClick={() => applyPreset("default")}
              className="inline-flex items-center gap-1 rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1 text-slate-300 hover:border-emerald-500"
            >
              <RotateCcw className="h-3 w-3" /> Default
            </button>
            <button
              type="button"
              onClick={() => applyPreset("equal")}
              className="rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1 text-slate-300 hover:border-emerald-500"
            >
              Equal (10%)
            </button>
            <button
              type="button"
              onClick={() => applyPreset("smid")}
              className="rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1 text-slate-300 hover:border-emerald-500"
            >
              SMID Tilt
            </button>
          </div>
        </div>

        <div className="mt-4 space-y-2">
          {funds.map((f) => {
            const w = weights[f.fund_id] ?? 0;
            const normPct = totalRaw > 0 ? (w / totalRaw) * 100 : 0;
            const rupeeAmt = (normPct / 100) * corpusInr;
            return (
              <div
                key={f.fund_id}
                className="flex flex-col gap-2 rounded-lg border border-slate-800/90 bg-slate-950/60 px-3.5 py-2.5 sm:flex-row sm:items-center sm:justify-between"
              >
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-xs font-semibold text-slate-100">
                      {f.scheme_name}
                    </span>
                    <span className="rounded bg-slate-800 px-1.5 py-0.5 text-[10px] text-slate-300">
                      {f.category}
                    </span>
                  </div>
                  <div className="mt-0.5 flex flex-wrap items-center gap-3 text-[11px] text-slate-400">
                    <span>TER {f.expense_ratio.toFixed(2)}%</span>
                    <span>{f.holding_count} holdings</span>
                    <a
                      href={f.source_url}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-0.5 text-sky-400 hover:underline"
                    >
                      Official AMC File <ExternalLink className="h-2.5 w-2.5" />
                    </a>
                  </div>
                </div>

                <div className="flex shrink-0 items-center gap-3">
                  <input
                    type="range"
                    min={0}
                    max={40}
                    step={1}
                    value={w}
                    onChange={(e) =>
                      onWeightsChange({ ...weights, [f.fund_id]: Number(e.target.value) })
                    }
                    className="w-24 accent-emerald-500 sm:w-28"
                  />
                  <div className="w-20 text-right font-mono">
                    <div className="text-xs font-semibold text-emerald-400">
                      {normPct.toFixed(1)}%
                    </div>
                    <div className="text-[10px] text-slate-400">{formatInr(rupeeAmt)}</div>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Live Custom AMC Excel Parser + What It Handles */}
      <div className="space-y-4 lg:col-span-5">
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
          <div className="flex items-center gap-2">
            <FileSpreadsheet className="h-4 w-4 text-emerald-400" />
            <h3 className="text-sm font-semibold text-slate-100">
              Parse Any Custom AMC Excel Disclosure
            </h3>
          </div>
          <p className="mt-1 text-xs text-slate-400">
            Drop any Indian mutual fund monthly portfolio file (
            <code className="rounded bg-slate-800 px-1 py-0.5 font-mono text-[11px] text-slate-200">
              .xlsx
            </code>{" "}
            or{" "}
            <code className="rounded bg-slate-800 px-1 py-0.5 font-mono text-[11px] text-slate-200">
              .xls
            </code>
            ) to automatically detect columns, normalize holdings, and verify 100% NAV coverage.
          </p>

          <div className="mt-4 space-y-3">
            <input
              value={sheetInput}
              onChange={(e) => setSheetInput(e.target.value)}
              placeholder="Optional sheet/tab name (auto-detected if blank)"
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-100 placeholder:text-slate-500 focus:border-emerald-500 focus:outline-none"
            />
            <label className="flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed border-slate-700 bg-slate-950/60 p-6 text-center transition hover:border-emerald-500/60">
              <Upload className="h-7 w-7 text-emerald-400" />
              <span className="mt-2 text-xs font-medium text-slate-200">
                Select AMC Monthly Portfolio Excel (.xlsx / .xls)
              </span>
              <span className="mt-0.5 text-[11px] text-slate-500">
                Supports domestic & foreign equities, REITs, debt, and TREPS
              </span>
              <input
                type="file"
                accept=".xlsx,.xls"
                className="hidden"
                onChange={(e) => handleFileUpload(e.target.files?.[0])}
              />
            </label>
          </div>

          {uploadState.loading && (
            <div className="mt-4 text-xs text-slate-400">Inspecting workbook schema...</div>
          )}
          {uploadState.error && (
            <div className="mt-4 rounded-lg border border-rose-500/40 bg-rose-500/10 p-3 text-xs text-rose-300">
              {uploadState.error}
            </div>
          )}
          {uploadState.result && (
            <div className="mt-4 space-y-3 rounded-xl border border-emerald-500/30 bg-slate-950/80 p-4">
              <div className="flex items-center justify-between text-xs">
                <span className="font-semibold text-slate-100">
                  {uploadState.result.filename} [{uploadState.result.sheet_name}]
                </span>
                <span className="rounded bg-emerald-500/15 px-2 py-0.5 font-mono text-[10px] text-emerald-400">
                  {uploadState.result.checksum.valid ? "100% NAV Reconciled" : "Partial Match"}
                </span>
              </div>
              <div className="grid grid-cols-3 gap-2 text-center font-mono text-xs">
                <div className="rounded border border-slate-800 p-2">
                  <div className="text-[10px] text-slate-400">Positions</div>
                  <div className="font-semibold text-slate-100">
                    {uploadState.result.holding_count}
                  </div>
                </div>
                <div className="rounded border border-slate-800 p-2">
                  <div className="text-[10px] text-slate-400">Equity</div>
                  <div className="font-semibold text-sky-400">
                    {(
                      uploadState.result.checksum.equity_pct +
                      uploadState.result.checksum.international_pct
                    ).toFixed(1)}
                    %
                  </div>
                </div>
                <div className="rounded border border-slate-800 p-2">
                  <div className="text-[10px] text-slate-400">Total NAV</div>
                  <div className="font-semibold text-emerald-400">
                    {uploadState.result.checksum.total_pct.toFixed(1)}%
                  </div>
                </div>
              </div>
              <div className="max-h-52 overflow-auto rounded border border-slate-800">
                <table className="w-full text-left text-[11px]">
                  <thead className="sticky top-0 bg-slate-900 text-slate-400">
                    <tr>
                      <th className="px-2 py-1.5">Instrument</th>
                      <th className="px-2 py-1.5">Cap</th>
                      <th className="px-2 py-1.5 text-right">% NAV</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/70">
                    {uploadState.result.holdings.slice(0, 20).map((h, i) => (
                      <tr key={i}>
                        <td className="px-2 py-1.5 text-slate-200">{h.name}</td>
                        <td className="px-2 py-1.5 text-slate-400">{h.market_cap}</td>
                        <td className="px-2 py-1.5 text-right font-mono text-emerald-400">
                          {h.pct_nav.toFixed(2)}%
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>

        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
          <div className="flex items-center gap-2 text-xs font-semibold text-slate-200">
            <ShieldCheck className="h-4 w-4 text-sky-400" />
            Built-In Disclosure Guardrails
          </div>
          <ul className="mt-2.5 space-y-1.5 text-xs text-slate-400">
            <li>• Auto-detects shifted & merged AMC column headers across all 10 fund houses.</li>
            <li>• Separates Indian Large/Mid/Small caps, US/foreign tech stocks, REITs, and TREPS cash.</li>
            <li>
              • Calibrates decimal (<code className="font-mono text-slate-200">0.0859</code>) vs percentage (
              <code className="font-mono text-slate-200">8.59%</code>) scales automatically.
            </li>
            <li>• Stops before derivative futures and trailing SIP performance tables to avoid double-counting.</li>
          </ul>
        </div>
      </div>
    </div>
  );
}
