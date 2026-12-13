# AI Workflow, Architecture & Guardrails (`AI_WORKFLOW.md`)

> Evaluation note: *"How you use AI is part of the evaluation."*  
> This document details exactly **where AI is used**, **where AI is deliberately forbidden**, and **which real-world failure modes were caught and mitigated** during development.

---

## 1. Core Design Principle: Deterministic Math, AI for Ambiguity

| Task | Engine Used | Why |
|---|---|---|
| Parsing unfamiliar AMC monthly `.xlsx`/`.xls` disclosure layouts | **Gemini 2.5 Flash Structured Output** (`SheetSchemaSpec`) + **Deterministic Verifier** | Every AMC places headers on different rows (row 1 to row 9), reorders `ISIN` vs `Instrument Name`, and formats `% to NAV` differently (`0.0859` vs `8.59`). AI maps the schema; Python verifies ISIN regex hits and 100% NAV checksums. |
| Look-through stock weights, sector cuts, market-cap splits, overlap matrix | **Pure Python (`numpy` / `pandas`)** | Zero tolerance for arithmetic hallucination. Every holding reconciles via canonical 12-char ISIN. |
| `10 → 5` Fund Consolidation Optimizer | **SciPy SLSQP + Combinatorial Search** | Exact convex weight optimization over the 252 5-fund subsets to preserve look-through stock exposure while reducing expense ratio. |
| Trailing CAGR, Rolling Returns, SIP/Lump-Sum XIRR, Sharpe, Sortino, Drawdown | **Pure Python (`scipy.optimize.brentq`)** | Exact ACT/365 cashflow math evaluated on aligned AMFI NAV dates, including identical-cashflow benchmark counterfactuals. |
| Natural-language portfolio Q&A & "What-If" rebalancing | **Gemini 2.5 Flash Function Calling** | The LLM cannot guess numbers—it must call live Python tools (`get_portfolio_summary`, `simulate_weight_change`, `get_performance_and_xirr`, etc.), and the UI displays the exact tool-call trace. |
| Investment Committee (IC) Diagnostic Memo | **Gemini 2.5 Flash** (grounded in verified JSON) + deterministic fallback | Synthesizes computed tables into executive commentary without touching raw calculations. |

---

## 2. Real-World Data Traps Caught & Fixed During Parsing

Inspecting official November 30, 2026 disclosures across 10 different AMCs uncovered five non-obvious edge cases that naive scripts or raw LLM prompts miss:

1. **Extension Mismatch (`.xls` containing `.xlsx` ZIP bytes):**  
   PPFAS and Nippon India serve `.xlsx` (OOXML ZIP `PK\x03\x04`) payloads with `.xls` extensions, causing `xlrd` and filename-based `openpyxl` calls to fail.  
   *Fix:* Inspect raw magic bytes and pass `io.BytesIO(bytes)` directly into `openpyxl` or `xlrd`.

2. **Decimal (`0.0859`) vs Percentage (`8.59`) Scale Drift + String Artifacts:**  
   PPFAS, ICICI Prudential, Axis, and Nippon store `% to NAV` as decimal fractions (`0.00–1.00`), while SBI, Kotak, HDFC, Quant, and Motilal store `0.00–100.00`. Nippon also contains literal strings like `"$0.00%"`, and Kotak appends `"0.00 #"`.  
   *Fix:* Strip footnote markers and auto-calibrate scale using physical holdings sum (`0.50 <= sum <= 1.35` → `× 100`).

3. **Substring Collision (`"Samvardhana Motherson"` matching `"others"`):**  
   Early section-transition heuristics matched `"others"` as a substring inside `"Samvardhana Motherson International Limited"`, prematurely switching SBI, Motilal, Nippon, and Quant equity rows into the `Debt & Cash` bucket!  
   *Fix:* Restrict section-header transitions strictly to rows **without** a valid security ISIN and enforce regex word boundaries (`\bothers\b`). Every AMC is then verified through a `94%–106%` NAV checksum gate.

4. **Side-by-Side Summary Tables & Group Subtotal Rows:**  
   Motilal Oswal embeds a secondary Sector Allocation table in columns 9–10 alongside the main holdings table (columns 0–6), while ICICI Prudential places group subtotal numbers directly on `"Money Market Instruments"` and `"Treasury Bills"` header rows (which would double-count holdings if ingested).  
   *Fix:* Bound row inspection to the detected main table columns and skip non-ISIN group headers even when subtotal cells are populated.

5. **Trailing Derivative / SIP Annexures & Foreign Equities:**  
   PPFAS appends foreign US stocks (`US02079K3059` Alphabet, `US64110L1061` Netflix, `US0231351067` Amazon, `US5949181045` Microsoft), REITs (`INE041025011`), derivative futures, and 5-year SIP performance tables at the bottom of the same sheet.  
   *Fix:* Explicitly stop at `GRAND TOTAL` / `Total Net Assets`, classify non-`IN` ISINs under `International Equity` rather than dropping or mislabeling them as Small Cap, and exclude futures from physical look-through weights.

---

## 3. Anti-Hallucination Guardrails in AI Features

- **Zero-Key Graceful Degradation:** Evaluators can run the full platform immediately without API keys (deterministic verifier + grounded deterministic advisor + deterministic IC memo) or paste a free-tier Google AI Studio `GEMINI_API_KEY` in the UI header to switch live to `gemini-2.5-flash`.
- **Auditable Tool Traces:** Every Copilot response returns `tools_called` alongside the answer so reviewers can confirm which Python analytics functions produced every cited percentage and rupee figure.
- **Automated Regression Suite (`pytest`):** Unit tests in `tests/` verify XIRR parity, look-through conservation, overlap symmetry, consolidation weight bounds, and real PPFAS/ICICI disclosure checksums.
