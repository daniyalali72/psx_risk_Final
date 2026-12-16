# Viva Questions — likely examiner questions with short answers

1. **What is data leakage and how did you prevent it?** Using information
   unavailable at prediction time. Features use only data ≤ t; labels are in
   a separate module; scaler fit on train only; truncation test proves
   features at t are unchanged when later rows are removed.
2. **Why chronological splits instead of random?** Random splits let the
   model train on the future and test on the past, inflating scores and
   hiding regime change. Chronological splits mimic real deployment.
3. **Why the 5-session embargo?** Labels look 5 sessions ahead; without a
   gap, train labels would be computed from validation/test-period prices.
   We remove 5 sessions on either side of each boundary.
4. **Why is accuracy misleading here?** Classes are imbalanced (High
   20.30% in test); always predicting Low gives 46.2% accuracy but catches
   zero High-risk days. We report macro-F1, balanced accuracy, High
   precision/recall and PR-AUC.
5. **Define your risk label.** drop = max(0,(Close_t − min Low t+1..t+5)/
   Close_t); Low <2%, Medium 2–<5%, High ≥5%. Project-defined, not official.
6. **Why class_weight balanced?** So rare High days count more during
   training instead of being swamped by Low; no synthetic resampling.
7. **How did you handle stock splits/bonus issues?** Daily moves >10.1%
   flagged (14 found); rows with a jump in label window or 60-session
   lookback are invalid; jump returns are excluded from the market proxy.
8. **Why wasn't Random Forest much better?** There is no statistically detectable difference (95% interval −0.022 to +0.027)
   between Random Forest and the simple volatility rule on this test
   period (point estimates 0.4389 vs 0.4358). Downside risk is
   noisy; most signal is volatility, which the simple rule already
   captures. The system's value is its probability estimates,
   explanations, and leakage-controlled pipeline. (Date-block bootstrap: RF − vol rule
   +0.0031, 95% interval [−0.0222, +0.0274] includes zero; predictions
   regenerated from frozen models under a disclosed authorised
   exception, verified identical to the original test run.)
9. **What is the market proxy? Why not KSE-100?** No verified KSE-100 file
   was available, so we used the equal-weight mean return of our 15 stocks
   and never call it KSE-100.
10. **What does PR-AUC tell you?** Ranking quality for a class; baseline =
    prevalence. RF High PR-AUC 0.3719 vs prevalence 0.2030 — real but modest.
11. **Why scale for Logistic Regression but not Random Forest?** LR is
    distance/coefficient based and needs comparable scales; trees split on
    thresholds and are scale-invariant.
12. **How were hyperparameters chosen?** Validation macro-F1 only
    (LR C=0.1; RF depth 20, leaf 5, max_features sqrt). Test touched once.
13. **Why evaluate test exactly once?** Repeated test peeking becomes
    implicit tuning and overfits the test set.
14. **Overlapping label windows — problem?** Neighbouring rows share future
    days, so labels are correlated; metrics' effective sample size is
    smaller than row count. Noted as a limitation.
15. **Ex-dividend drops?** Drops under 10.1% aren't flagged, so small
    ex-dividend falls remain and can look like downside moves. Limitation.
16. **Are probabilities calibrated?** Not explicitly; they are model
    estimates (RF vote fractions), useful for ranking, not guarantees.
17. **Which features matter most?** vol_20, mkt_vol_20, vol_10 by impurity
    and permutation importance — volatility predicts downside risk.
18. **Why ratios/returns, not price levels?** So a Rs 100 and Rs 1000 stock
    are comparable and the model learns behaviour, not price magnitude.
19. **What happens on a date right after a split?** Dashboard returns
    "not enough clean history" — no prediction from contaminated features.
20. **Is this financial advice / would you deploy it?** No. Educational
    tool; macro-F1 0.4389 and regime drift mean it must not drive trades
    without much more validation, calibration and live monitoring.
