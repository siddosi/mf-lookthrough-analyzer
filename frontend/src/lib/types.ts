export interface FundSummary {
  fund_id: string;
  scheme_code: string;
  isin: string;
  scheme_name: string;
  amc: string;
  category: string;
  expense_ratio: number;
  default_weight_pct: number;
  benchmark_name: string;
  source_url: string;
  checksum: {
    equity_pct: number;
    international_pct: number;
    debt_cash_reit_pct: number;
    total_pct: number;
    valid: boolean;
  };
  holding_count: number;
}

export interface BenchmarkInfo {
  benchmark_id: string;
  scheme_code: string;
  name: string;
  short_name: string;
}

export interface StockContributor {
  fund_id: string;
  scheme_name: string;
  fund_weight_pct: number;
  stock_in_fund_pct: number;
  contribution_pct: number;
}

export interface CombinedStock {
  isin: string;
  name: string;
  sector: string;
  market_cap: string;
  asset_class: string;
  combined_weight_pct: number;
  fund_count: number;
  contributors: StockContributor[];
}

export interface SectorRow {
  sector: string;
  portfolio_pct: number;
  benchmark_pct: number;
  active_diff_pct: number;
}

export interface MarketCapRow {
  bucket: string;
  weight_pct: number;
}

export interface OverlapPair {
  fund_a_id: string;
  fund_a_name: string;
  fund_b_id: string;
  fund_b_name: string;
  overlap_pct: number;
  jaccard_pct: number;
  cosine_pct: number;
  shared_stock_count: number;
  avg_ter_pct: number;
  redundancy_flag: boolean;
  top_shared_stocks: {
    isin: string;
    name: string;
    fund_a_pct: number;
    fund_b_pct: number;
    overlap_pct: number;
  }[];
}

export interface ConsolidationResult {
  original_fund_count: number;
  target_fund_count: number;
  exposure_retention_cosine_pct: number;
  current_weighted_ter_pct: number;
  optimized_weighted_ter_pct: number;
  ter_savings_bps: number;
  recommended_funds: {
    fund_id: string;
    scheme_name: string;
    category: string;
    expense_ratio_pct: number;
    current_weight_pct: number;
    recommended_weight_pct: number;
  }[];
  dropped_funds: {
    fund_id: string;
    scheme_name: string;
    category: string;
    expense_ratio_pct: number;
  }[];
}

export interface StressScenario {
  id: string;
  title: string;
  description: string;
  estimated_portfolio_impact_pct: number;
  severity: string;
}

export interface RiskMetrics {
  cagr_1y_pct: number | null;
  cagr_3y_pct: number | null;
  cagr_5y_pct: number | null;
  benchmark_cagr_1y_pct: number | null;
  benchmark_cagr_3y_pct: number | null;
  benchmark_cagr_5y_pct: number | null;
  full_period_cagr_pct: number | null;
  benchmark_full_cagr_pct: number | null;
  volatility_pct: number | null;
  benchmark_volatility_pct: number | null;
  sharpe: number | null;
  benchmark_sharpe: number | null;
  sortino: number | null;
  beta: number | null;
  jensen_alpha_pct: number | null;
  tracking_error_pct: number | null;
  information_ratio: number | null;
  up_capture_pct: number | null;
  down_capture_pct: number | null;
  max_drawdown_pct: number | null;
  max_drawdown_peak: string | null;
  max_drawdown_trough: string | null;
  max_drawdown_recovery: string | null;
  benchmark_max_drawdown_pct: number | null;
}

export interface AnalyzeResponse {
  as_of: string;
  benchmark_id: string;
  benchmark_name: string;
  lookthrough: {
    active_fund_count: number;
    weights_pct: Record<string, number>;
    weighted_expense_ratio_pct: number;
    total_unique_stocks: number;
    effective_number_of_stocks: number;
    total_equity_pct: number;
    top5_concentration_pct: number;
    top10_concentration_pct: number;
    top20_concentration_pct: number;
    stocks: CombinedStock[];
    stealth_heavyweights: CombinedStock[];
    concentration_alerts: CombinedStock[];
    sectors: SectorRow[];
    market_cap: MarketCapRow[];
    asset_classes: { asset_class: string; weight_pct: number }[];
  };
  overlap: {
    funds: { fund_id: string; scheme_name: string; amc: string }[];
    overlap_matrix_pct: number[][];
    jaccard_matrix_pct: number[][];
    avg_weighted_overlap_pct: number;
    high_overlap_pairs: OverlapPair[];
    all_pairs: OverlapPair[];
  };
  consolidation: ConsolidationResult;
  stress_scenarios: StressScenario[];
  performance: {
    portfolio_metrics: RiskMetrics;
    per_fund_metrics: (RiskMetrics & {
      fund_id: string;
      scheme_name: string;
      amc: string;
      category: string;
      weight_pct: number;
      expense_ratio_pct: number;
    })[];
    growth_curve: {
      date: string;
      portfolio: number;
      benchmark: number;
      portfolio_dd_pct: number;
      benchmark_dd_pct: number;
    }[];
    rolling_1y: {
      points: { date: string; portfolio_pct: number; benchmark_pct: number }[];
      beat_rate: number | null;
      avg_alpha_pct: number | null;
    };
    rolling_3y: {
      points: { date: string; portfolio_pct: number; benchmark_pct: number }[];
      beat_rate: number | null;
      avg_alpha_pct: number | null;
    };
    xirr: {
      mode: string;
      years: number;
      total_invested_inr: number;
      portfolio_value_inr: number;
      benchmark_value_inr: number;
      wealth_alpha_inr: number;
      portfolio_xirr_pct: number | null;
      benchmark_xirr_pct: number | null;
      xirr_spread_pct: number | null;
      installment_count: number;
      start_date: string;
      end_date: string;
      timeline: {
        date: string;
        invested_inr: number;
        portfolio_value_inr: number;
        benchmark_value_inr: number;
      }[];
    };
    nav_date_range: [string, string];
  };
}

export interface AnalyzePayload {
  weights: Record<string, number>;
  benchmark_id: "nifty500" | "nifty50";
  sip_mode: "sip" | "lump_sum";
  sip_amount_inr: number;
  sip_years: number;
  step_up_pct: number;
  target_consolidated_funds: number;
  risk_free_rate_pct: number;
}
