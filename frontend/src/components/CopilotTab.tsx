"use client";

import { useEffect, useState } from "react";
import { Bot, CheckCircle2, Cpu, Download, FileText, RefreshCw, Send, ChevronDown } from "lucide-react";
import { askCopilotApi, generateMemoApi } from "@/lib/api";
import type { AnalyzePayload } from "@/lib/types";
import { SimpleMarkdown } from "./SimpleMarkdown";

interface Message {
  role: "user" | "assistant";
  content: string;
  mode?: string;
  tools_called?: { tool: string; args: Record<string, unknown> }[];
}

const TOOL_LABELS: Record<string, string> = {
  get_portfolio_summary: "Look-Through Engine",
  get_sector_and_stress_breakdown: "Sector & Stress Engine",
  get_overlap_and_consolidation: "Overlap & Simplifier Engine",
  get_performance_and_xirr: "XIRR & Risk Engine",
  search_stock_exposure: "ISIN Stock Lookup",
  simulate_weight_change: "What-If Rebalance Simulator",
};

const SUGGESTED_PROMPTS = [
  "Which funds overlap the most and how can I simplify to 5 funds?",
  "What is my combined exposure to HDFC Bank and ICICI Bank?",
  "Compare my 5-year SIP XIRR, Sharpe, and Max Drawdown vs Nifty 500.",
  "What happens if I exit Axis Large Cap & Quant Small Cap and put 25% into Parag Parikh?",
];

export function CopilotTab({
  weights,
  benchmarkId,
  analysisPayload,
}: {
  weights: Record<string, number>;
  benchmarkId: "nifty500" | "nifty50";
  analysisPayload: AnalyzePayload;
}) {
  const [messages, setMessages] = useState<Message[]>([
    {
      role: "assistant",
      content:
        "Ask me anything about your portfolio—hidden stock overlap, sector tilts, SIP XIRR vs benchmark, or What-If rebalancing. Every number is computed live from verified AMC holdings and AMFI NAV history.",
    },
  ]);
  const [input, setInput] = useState("");
  const [loadingChat, setLoadingChat] = useState(false);
  const [openTraceIdx, setOpenTraceIdx] = useState<number | null>(null);

  const [memoText, setMemoText] = useState("");
  const [memoMode, setMemoMode] = useState("");
  const [loadingMemo, setLoadingMemo] = useState(false);

  const handleGenerateMemo = async () => {
    setLoadingMemo(true);
    try {
      const res = await generateMemoApi({
        analysis_request: analysisPayload,
      });
      setMemoText(res.memo_markdown);
      setMemoMode(res.mode);
    } finally {
      setLoadingMemo(false);
    }
  };

  // Auto-generate the IC Memo when opening the tab so there is never an empty box
  useEffect(() => {
    if (!memoText) {
      void handleGenerateMemo();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const sendQuestion = async (q: string) => {
    const trimmed = q.trim();
    if (!trimmed || loadingChat) return;
    setInput("");
    setMessages((prev) => [...prev, { role: "user", content: trimmed }]);
    setLoadingChat(true);
    try {
      const res = await askCopilotApi({
        question: trimmed,
        weights,
        benchmark_id: benchmarkId,
      });
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: res.answer,
          mode: res.mode,
          tools_called: res.tools_called,
        },
      ]);
    } catch (e) {
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: `Unable to reach the analytics engine: ${
            e instanceof Error ? e.message : "Unknown error"
          }`,
        },
      ]);
    } finally {
      setLoadingChat(false);
    }
  };

  const downloadMemo = () => {
    const blob = new Blob([memoText], { type: "text/markdown;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "portfolio-diagnostic-memo.md";
    a.click();
    URL.revokeObjectURL(url);
  };

  const isGeminiMode = (m?: string) => Boolean(m && m.includes("gemini"));

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
      {/* Grounded Portfolio Copilot */}
      <div className="flex h-[680px] flex-col rounded-xl border border-slate-800 bg-slate-900/70 lg:col-span-6">
        <div className="flex items-center justify-between gap-2 border-b border-slate-800 px-5 py-3.5">
          <div className="flex items-center gap-2">
            <Bot className="h-4 w-4 text-emerald-400" />
            <h3 className="text-sm font-semibold text-slate-100">Portfolio Copilot</h3>
          </div>
          <span className="inline-flex items-center gap-1.5 whitespace-nowrap rounded-full border border-slate-700 bg-slate-950 px-2.5 py-0.5 text-[11px] text-slate-300">
            <Cpu className="h-3 w-3 text-emerald-400" />
            Grounded Quant Engine
          </span>
        </div>

        {/* Prompt Chips */}
        <div className="flex flex-wrap gap-1.5 border-b border-slate-800/80 px-4 py-2.5">
          {SUGGESTED_PROMPTS.map((p) => (
            <button
              key={p}
              type="button"
              onClick={() => sendQuestion(p)}
              className="rounded-full border border-slate-700/80 bg-slate-950/70 px-2.5 py-1 text-left text-[11px] text-slate-300 transition hover:border-emerald-500/50 hover:text-emerald-300"
            >
              {p}
            </button>
          ))}
        </div>

        {/* Messages */}
        <div className="flex-1 space-y-4 overflow-y-auto p-4">
          {messages.map((m, idx) => (
            <div
              key={idx}
              className={`flex flex-col ${m.role === "user" ? "items-end" : "items-start"}`}
            >
              <div
                className={`max-w-[94%] rounded-xl px-4 py-3 text-xs leading-relaxed ${
                  m.role === "user"
                    ? "whitespace-pre-wrap bg-emerald-500 font-medium text-slate-950"
                    : "border border-slate-800 bg-slate-950/80 text-slate-200"
                }`}
              >
                {m.role === "user" ? m.content : <SimpleMarkdown content={m.content} />}
              </div>

              {m.tools_called && m.tools_called.length > 0 && (
                <div className="mt-1.5 flex flex-col items-start gap-1">
                  <button
                    type="button"
                    onClick={() => setOpenTraceIdx(openTraceIdx === idx ? null : idx)}
                    className="inline-flex items-center gap-1 text-[10px] text-slate-400 hover:text-emerald-300"
                  >
                    <CheckCircle2 className="h-3 w-3 text-emerald-400" />
                    Verified via {m.tools_called.map((tc) => TOOL_LABELS[tc.tool] || tc.tool).join(" + ")}
                    <ChevronDown
                      className={`h-3 w-3 transition-transform ${
                        openTraceIdx === idx ? "rotate-180" : ""
                      }`}
                    />
                  </button>
                  {openTraceIdx === idx && (
                    <div className="flex flex-wrap gap-1.5 rounded border border-slate-800 bg-slate-950 px-2.5 py-1.5 font-mono text-[10px] text-sky-300">
                      {m.tools_called.map((tc, tIdx) => (
                        <span key={tIdx}>
                          {tc.tool}({Object.keys(tc.args).length ? JSON.stringify(tc.args) : ""})
                        </span>
                      ))}
                      <span className="text-slate-500">
                        · {isGeminiMode(m.mode) ? "Gemini 2.5 Flash" : "Grounded Quant"}
                      </span>
                    </div>
                  )}
                </div>
              )}
            </div>
          ))}
          {loadingChat && (
            <div className="text-xs text-slate-400">Computing verified portfolio response...</div>
          )}
        </div>

        {/* Input */}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            sendQuestion(input);
          }}
          className="flex gap-2 border-t border-slate-800 p-3"
        >
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask about stock exposure, overlap, SIP XIRR, or a What-If trade..."
            className="flex-1 rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-100 placeholder:text-slate-500 focus:border-emerald-500 focus:outline-none"
          />
          <button
            type="submit"
            disabled={loadingChat}
            className="inline-flex shrink-0 items-center gap-1.5 rounded-lg bg-emerald-500 px-4 py-2 text-xs font-semibold text-slate-950 transition hover:bg-emerald-400 disabled:opacity-50"
          >
            <Send className="h-3.5 w-3.5" />
            Ask
          </button>
        </form>
      </div>

      {/* Investment Committee Memo */}
      <div className="flex h-[680px] flex-col rounded-xl border border-slate-800 bg-slate-900/70 lg:col-span-6">
        <div className="flex items-center justify-between gap-2 border-b border-slate-800 px-5 py-3.5">
          <div className="flex min-w-0 items-center gap-2">
            <FileText className="h-4 w-4 shrink-0 text-sky-400" />
            <h3 className="truncate text-sm font-semibold text-slate-100">
              Investment Committee Memo
            </h3>
          </div>
          <div className="flex shrink-0 items-center gap-2">
            {memoText && (
              <button
                type="button"
                onClick={downloadMemo}
                className="inline-flex items-center gap-1 whitespace-nowrap rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1.5 text-xs text-slate-200 hover:border-slate-500"
              >
                <Download className="h-3.5 w-3.5" />
                Export .md
              </button>
            )}
            <button
              type="button"
              onClick={handleGenerateMemo}
              disabled={loadingMemo}
              className="inline-flex items-center gap-1.5 whitespace-nowrap rounded-lg bg-sky-500 px-3 py-1.5 text-xs font-semibold text-slate-950 transition hover:bg-sky-400 disabled:opacity-50"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${loadingMemo ? "animate-spin" : ""}`} />
              {loadingMemo ? "Updating..." : "Refresh Memo"}
            </button>
          </div>
        </div>

        <div className="flex-1 overflow-y-auto p-5">
          {memoText ? (
            <div className="space-y-2">
              <div className="inline-flex items-center gap-1.5 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-0.5 text-[10px] text-emerald-300">
                <CheckCircle2 className="h-3 w-3" />
                {isGeminiMode(memoMode)
                  ? "Synthesized by Gemini 2.5 Flash from verified portfolio metrics"
                  : "Compiled directly from verified Nov 2026 disclosures & AMFI NAVs"}
              </div>
              <SimpleMarkdown content={memoText} />
            </div>
          ) : (
            <div className="flex h-full items-center justify-center text-xs text-slate-400">
              Compiling Investment Committee diagnostic memo...
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
