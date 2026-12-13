import type { AnalyzePayload, AnalyzeResponse, BenchmarkInfo, FundSummary } from "./types";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";

export async function fetchFunds(): Promise<{
  as_of: string;
  benchmarks: BenchmarkInfo[];
  funds: FundSummary[];
}> {
  const res = await fetch(`${API_BASE}/api/funds`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Failed to load funds (${res.status})`);
  return res.json();
}

export async function fetchAnalysis(payload: AnalyzePayload): Promise<AnalyzeResponse> {
  const res = await fetch(`${API_BASE}/api/analyze`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error(`Analysis failed (${res.status})`);
  return res.json();
}

export async function askCopilotApi(params: {
  question: string;
  weights: Record<string, number>;
  benchmark_id: "nifty500" | "nifty50";
  api_key?: string;
}): Promise<{
  answer: string;
  mode: string;
  tools_called: { tool: string; args: Record<string, unknown> }[];
}> {
  const res = await fetch(`${API_BASE}/api/copilot`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(params),
  });
  if (!res.ok) throw new Error(`Copilot failed (${res.status})`);
  return res.json();
}

export async function generateMemoApi(params: {
  analysis_request: AnalyzePayload;
  api_key?: string;
}): Promise<{ memo_markdown: string; mode: string }> {
  const res = await fetch(`${API_BASE}/api/memo`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(params),
  });
  if (!res.ok) throw new Error(`Memo generation failed (${res.status})`);
  return res.json();
}

export async function parseUploadApi(
  file: File,
  sheetName?: string,
  apiKey?: string
): Promise<{
  filename: string;
  sheet_name: string;
  mapping_source: string;
  scale_applied: number;
  checksum: {
    equity_pct: number;
    international_pct: number;
    debt_cash_reit_pct: number;
    total_pct: number;
    valid: boolean;
  };
  holding_count: number;
  holdings: {
    isin: string;
    name: string;
    sector: string;
    market_cap: string;
    asset_class: string;
    pct_nav: number;
  }[];
}> {
  const form = new FormData();
  form.append("file", file);
  if (sheetName) form.append("sheet_name", sheetName);
  if (apiKey) form.append("api_key", apiKey);

  const res = await fetch(`${API_BASE}/api/parse-upload`, {
    method: "POST",
    body: form,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || `Upload failed (${res.status})`);
  }
  return res.json();
}
