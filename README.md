# LookThrough.AI — Mutual Fund Portfolio X-Ray & Quant Copilot

An institutional-grade Indian Mutual Fund Look-Through, Overlap, Risk & XIRR Analyzer built for **zero-setup execution** (works 100% out-of-the-box with no external API keys required, with optional Google Gemini support).

- **GitHub:** `https://github.com/siddosi/mf-lookthrough-analyzer`

## Why This Architecture?
In financial analytics, LLMs must never perform mental arithmetic or invent NAVs/weights. This project cleanly separates responsibilities:
- **Deterministic Quant Engine (`backend/analytics/`):** Exact ISIN look-through aggregation, effective stock breadth (`1/HHI`), `10×10` pairwise overlap (`sum(min(w_A, w_B))`), style-balanced `10 → K` portfolio simplification, ACT/365 XIRR (`scipy.optimize.brentq`) against identical-date benchmark counterfactuals, Sharpe, Sortino, Max Drawdown, Beta, Jensen's Alpha, and Stress Tests.
- **Schema-Adaptive Disclosure Parser & Grounded Copilot (`backend/etl/ai_parser.py`, `backend/ai/`):** Auto-detects AMC Excel layouts, calibrates decimal vs percentage scales, verifies `99.3%–100.1%` NAV checksums across all 10 funds, and runs live tool-backed Q&A + What-If rebalancing simulations without requiring any external LLM API keys.

## 10-Fund Universe (Official Nov 30, 2026 AMC Disclosures + Daily AMFI NAVs)
1. **Parag Parikh Flexi Cap Fund** (PPFAS — `122639`)
2. **SBI Large Cap Fund** (SBI — `119598`)
3. **Axis Large Cap Fund** (Axis — `120465`)
4. **ICICI Prudential Value Fund** (ICICI Prudential — `120323`)
5. **Mirae Asset Large & Midcap Fund** (Mirae Asset — `118834`)
6. **HDFC Mid Cap Fund** (HDFC — `118989`)
7. **Kotak Mid Cap Fund** (Kotak — `119775`)
8. **Motilal Oswal Midcap Fund** (Motilal Oswal — `127042`)
9. **Nippon India Small Cap Fund** (Nippon India — `118778`)
10. **Quant Small Cap Fund** (Quant — `120828`)

Benchmarked against **Nifty 500 TRI** (`147625` Motilal Oswal Nifty 500 Index Direct) and **Nifty 50 TRI** (`120716` UTI Nifty 50 Index Direct), with market-cap & industry masters sourced from NSE Indices constituent CSVs (`Nifty 100`, `Nifty Midcap 150`, `Nifty Smallcap 250`, `Nifty 500`).

---

## Run Locally (Zero Config Required)

### Windows 1-Command Launch
```powershell
.\start_app.ps1
```
Then open `http://localhost:3000`.

### Manual Setup (Backend + Frontend)
```bash
# 1. Backend API (port 8000)
.venv\Scripts\activate   # or: source .venv/bin/activate
pip install -r requirements.txt
pytest -v
uvicorn backend.api.main:app --reload --port 8000

# 2. Frontend Dashboard (port 3000)
cd frontend
npm install
npm run dev
```

## 1-Click Cloud Deployment
- **Backend (Render):** Includes `render.yaml` (`pip install -r requirements.txt` → `uvicorn backend.api.main:app --host 0.0.0.0 --port $PORT`). No environment keys required.
- **Frontend (Vercel):** Import the repo with Root Directory set to `frontend` and add `NEXT_PUBLIC_API_URL=<your-render-api-url>`.
