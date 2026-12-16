# Slides Outline (11 slides)

1. **Title** — project name, team (Hamza Ijaz, Syed Muhammad Daniyal Ali,
   Usman Musawar), CS351, instructor/TA. Figure: none.
2. **Problem** — PSX downside risk; volatility describes past, not next-week
   risk; no buy/sell advice. Figure: example price drop chart.
3. **Objectives O1–O6** — one line each. Table: objectives.
4. **Data** — 15 tickers, 37,119 rows, 2016–2026; market proxy instead of
   KSE-100 (no verified file). Table: per-ticker coverage.
5. **Labels** — 5-session downside, 2%/5% thresholds, class balance
   43.60/33.67/22.72. Figure: label definition diagram.
6. **Features & leakage control** — 17 features; features ≤ t, labels
   separate, truncation test, jump flagging. Figure: timeline diagram.
7. **Splits & models** — 70/15/15 chronological + embargo; LR vs RF vs
   majority vs volatility rule. Table: split dates/class mix.
8. **Results** — test macro-F1: RF 0.4389, vol rule 0.4358, LR 0.4269,
   majority 0.2107. Table: headline metrics.
9. **Honest verdict** — RF vs vol rule: no statistically detectable difference (95% interval −0.022 to +0.027)
   (point estimates 0.4389 vs 0.4358); LR best High
   recall 0.5028; value = probabilities, explanations, clean pipeline;
   volatility dominates importance. Figure: importance chart.
10. **Dashboard demo** — predict, gauge, charts, actual vs predicted,
    disclaimer. Figure: dashboard screenshot (TBD at demo time).
11. **Limitations & conclusion** — regime drift, ex-dividend, gaps,
    overlapping labels, not financial advice; reproducible pipeline.
