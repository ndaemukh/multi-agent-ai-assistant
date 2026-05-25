# Adapter Evidence

## Notes adapter
8 words of stakeholder context normalized into scope constraints and intent.

Evidence: Need a publishable recommendation, not only raw metrics.
Recommended use: Carry this into assumptions, stakeholder language, and scope guardrails.
Metrics: 8 words, 1 sentence blocks
Signals: Contains explicit constraint language.
Highlights: Need a publishable recommendation, not only raw metrics

## CSV adapter
CSV adapter found 3 rows with columns [symbol, skill_vs_naive, risk_score, regime]. First row: symbol=AAPL, skill_vs_naive=0.00, risk_score=0.80, regime=bearish.

Evidence: symbol,skill_vs_naive,risk_score,regime
AAPL,0.00,0.80,bearish
AMZN,0.01,0.79,bullish
MSFT,0.01,0.57,range-bound
Recommended use: Use this to support success criteria, evidence quality, and promotion or hold decisions.
Metrics: 3 rows, 4 columns, Numeric columns: skill_vs_naive, risk_score
Signals: Contains metrics that can support a promote/hold decision., Contains grouping fields that can shape comparisons or rollout slices.
Highlights: AAPL,0.00,0.80,bearish, AMZN,0.01,0.79,bullish, MSFT,0.01,0.57,range-bound
