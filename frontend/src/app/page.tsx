"use client";

import { useEffect, useMemo, useState } from "react";
import {
  Activity,
  Bot,
  Layers,
  PieChart as PieIcon,
  RotateCcw,
  Sliders,
  Sparkles,
} from "lucide-react";
import { BuilderUploadTab } from "@/components/BuilderUploadTab";
import { CopilotTab } from "@/components/CopilotTab";
import { LookThroughTab } from "@/components/LookThroughTab";
import { OverlapTab } from "@/components/OverlapTab";
import { PerformanceTab } from "@/components/PerformanceTab";
import { fetchAnalysis, fetchFunds } from "@/lib/api";
import type { AnalyzePayload, AnalyzeResponse, BenchmarkInfo, FundSummary } from "@/lib/types";

type TabId = "lookthrough" | "overlap" | "performance" | "copilot" | "builder";

export default function HomePage() {
  const [tab, setTab] = useState<TabId>("lookthrough");
  const [funds, setFunds] = useState<FundSummary[]>([]);
  const [benchmarks, setBenchmarks] = useState<BenchmarkInfo[]>([]);
  const [asOf, setAsOf] = useState<string>("2026-11-30");
  const [weights, setWeights] = useState<Record<string, number>>({});
  const [corpusInr, setCorpusInr] = useState<number>(1000000);
  const [isSimplifiedApplied, setIsSimplifiedApplied] = useState(false);

  const [params, setParams] = useState<Omit<AnalyzePayload, "weights">>({
    benchmark_id: "nifty500",
    sip_mode: "sip",
    sip_amount_inr: 25000,
    sip_years: 5,
    step_up_pct: 0,
    target_consolidated_funds: 5,
    risk_free_rate_pct: 6.5,
  });

  const [analysis, setAnalysis] = useState<AnalyzeResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    fetchFunds()
      .then((res) => {
        if (!active) return;
        setFunds(res.funds);
        setBenchmarks(res.benchmarks);
        setAsOf(res.as_of);
        const initW: Record<string, number> = {};
        res.funds.forEach((f) => {
          initW[f.fund_id] = f.default_weight_pct;
        });
        setWeights(initW);
      })
      .catch((err) => {
        if (!active) return;
        setError(err instanceof Error ? err.message : "Failed to connect to backend API");
        setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const payload = useMemo<AnalyzePayload>(
    () => ({ weights, ...params }),
    [weights, params]
  );

  useEffect(() => {
    if (Object.keys(weights).length === 0) return;
    let active = true;
    setLoading(true);
    const timer = setTimeout(() => {
      fetchAnalysis(payload)
        .then((res) => {
          if (!active) return;
          setAnalysis(res);
          setError(null);
        })
        .catch((err) => {
          if (!active) return;
          setError(err instanceof Error ? err.message : "Failed to analyze portfolio");
        })
        .finally(() => {
          if (active) setLoading(false);
        });
    }, 100);

    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [payload, weights]);

  const resetDefaultWeights = () => {
    const initW: Record<string, number> = {};
    funds.forEach((f) => {
      initW[f.fund_id] = f.default_weight_pct;
    });
    setWeights(initW);
    setIsSimplifiedApplied(false);
  };

  const navItems: { id: TabId; label: string; icon: React.ReactNode }[] = [
    { id: "lookthrough", label: "Look-Through", icon: <PieIcon className="h-3.5 w-3.5" /> },
    { id: "overlap", label: "Overlap & Simplify", icon: <Layers className="h-3.5 w-3.5" /> },
    { id: "performance", label: "Returns & XIRR", icon: <Activity className="h-3.5 w-3.5" /> },
    { id: "copilot", label: "AI Copilot & Memo", icon: <Bot className="h-3.5 w-3.5" /> },
    { id: "builder", label: "Portfolio & Upload", icon: <Sliders className="h-3.5 w-3.5" /> },
  ];

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      {/* Compact Header */}
      <header className="sticky top-0 z-30 border-b border-slate-800/90 bg-slate-950/95 backdrop-blur-md">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-2 px-4 py-2.5 sm:px-6">
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-gradient-to-br from-emerald-400 to-sky-500 text-slate-950 shadow shadow-emerald-500/20">
              <Sparkles className="h-4 w-4" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h1 className="text-sm font-bold tracking-tight text-slate-50 sm:text-base">
                  LookThrough.AI
                </h1>
                <span className="hidden rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2 py-0.5 font-mono text-[10px] text-emerald-400 sm:inline-block">
                  Holdings: {asOf} · {funds.length} Funds
                </span>
              </div>
              <p className="hidden text-[11px] text-slate-400 md:block">
                Mutual Fund Portfolio X-Ray, Overlap Simplifier & XIRR Copilot
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2 text-xs">
            <label className="flex items-center gap-1.5 rounded-lg border border-slate-800 bg-slate-900 px-2.5 py-1 text-slate-300">
              <span className="hidden text-slate-400 sm:inline">Benchmark:</span>
              <select
                value={params.benchmark_id}
                onChange={(e) =>
                  setParams((p) => ({
                    ...p,
                    benchmark_id: e.target.value as "nifty500" | "nifty50",
                  }))
                }
                className="bg-transparent font-medium text-emerald-400 focus:outline-none"
              >
                {benchmarks.length > 0 ? (
                  benchmarks.map((b) => (
                    <option key={b.benchmark_id} value={b.benchmark_id} className="bg-slate-900">
                      {b.short_name}
                    </option>
                  ))
                ) : (
                  <>
                    <option value="nifty500">Nifty 500 TRI</option>
                    <option value="nifty50">Nifty 50 TRI</option>
                  </>
                )}
              </select>
            </label>
          </div>
        </div>

        {/* Concise Navigation Tabs fitting cleanly at 800px+ */}
        <div className="mx-auto flex max-w-7xl items-center justify-between gap-1 px-4 sm:px-6">
          <div className="flex flex-wrap gap-0.5 sm:gap-1">
            {navItems.map((item) => {
              const active = tab === item.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => setTab(item.id)}
                  className={`inline-flex items-center gap-1.5 whitespace-nowrap border-b-2 px-2.5 py-2 text-xs font-medium transition sm:px-3.5 ${
                    active
                      ? "border-emerald-400 text-emerald-400"
                      : "border-transparent text-slate-400 hover:text-slate-200"
                  }`}
                >
                  {item.icon}
                  {item.label}
                </button>
              );
            })}
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6">
        {isSimplifiedApplied && (
          <div className="mb-4 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-emerald-500/40 bg-emerald-500/10 px-4 py-2.5 text-xs text-emerald-200">
            <span>
              Viewing simplified <strong>{params.target_consolidated_funds}-fund allocation</strong>{" "}
              (reduced overlap while retaining style & cap mix).
            </span>
            <button
              type="button"
              onClick={resetDefaultWeights}
              className="inline-flex items-center gap-1 rounded-lg border border-emerald-500/40 bg-slate-950/60 px-2.5 py-1 font-medium text-emerald-300 hover:bg-slate-950"
            >
              <RotateCcw className="h-3 w-3" />
              Restore 10-Fund Portfolio
            </button>
          </div>
        )}

        {error && (
          <div className="mb-6 rounded-xl border border-rose-500/40 bg-rose-500/10 p-4 text-xs text-rose-200">
            <strong>Backend Connection Notice:</strong> {error}. Make sure the FastAPI server is running on{" "}
            <code className="font-mono">http://127.0.0.1:8000</code>.
          </div>
        )}

        {!analysis && loading ? (
          <div className="flex h-72 items-center justify-center text-sm text-slate-400">
            Computing look-through exposures, overlap matrix & 5-year XIRR...
          </div>
        ) : (
          analysis && (
            <>
              {tab === "lookthrough" && (
                <LookThroughTab
                  data={analysis}
                  corpusInr={corpusInr}
                  onCorpusChange={setCorpusInr}
                />
              )}
              {tab === "overlap" && (
                <OverlapTab
                  data={analysis}
                  corpusInr={corpusInr}
                  targetFunds={params.target_consolidated_funds}
                  onTargetFundsChange={(k) =>
                    setParams((p) => ({ ...p, target_consolidated_funds: k }))
                  }
                  onApplyConsolidated={(nextW) => {
                    setWeights(nextW);
                    setIsSimplifiedApplied(true);
                    setTab("lookthrough");
                  }}
                />
              )}
              {tab === "performance" && (
                <PerformanceTab
                  data={analysis}
                  params={payload}
                  onParamsChange={(next) =>
                    setParams((p) => ({ ...p, ...next }))
                  }
                />
              )}
              {tab === "copilot" && (
                <CopilotTab
                  weights={weights}
                  benchmarkId={params.benchmark_id}
                  analysisPayload={payload}
                />
              )}
              {tab === "builder" && (
                <BuilderUploadTab
                  funds={funds}
                  weights={weights}
                  corpusInr={corpusInr}
                  onWeightsChange={(w) => {
                    setWeights(w);
                    setIsSimplifiedApplied(false);
                  }}
                />
              )}
            </>
          )
        )}
      </main>
    </div>
  );
}
