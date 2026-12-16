# Stage 0 Report — Layout & Specification

Date: 2026-12-10. Status: awaiting Danial's approval.

## Done
- Project layout created: `docs/ data/{raw,interim,processed} src/ tests/ reports/ models/ frontend/`.
- Danial's files placed unchanged: `AGENTS.md`, `requirements.txt`, `.gitignore`
  (from gitignore.txt), `src/config.py` (frozen constants).
- `docs/SPEC.md` written from the approved proposal + AGENTS.md rules
  (labels 2%/5% over 5 sessions, chronological 70/15/15 splits with
  5-session embargo, Logistic Regression + volatility baselines,
  Random Forest main model, FastAPI + plain HTML/JS/Plotly, SQLite).
- Raw data placed read-only in `data/raw/`: 15 ticker CSVs
  (OGDC, PPL, POL, HBL, MEBL, UBL, MCB, LUCK, MLCF, DGKC, FFC, EFERT,
  SYS, TRG, HUBC), 37,119 data rows total, newest-first as received.
  Source: historical files already held by the team (same files used in
  the team's earlier PSX work). No new data was fetched.
- No verified KSE-100 file exists, so SPEC defines a clearly-labelled
  equal-weighted **market proxy** instead (AGENTS.md rule 12).

## Not done / open questions
1. SPEC feature list is proposed, finalised at Stage 2 gate.
2. Corporate-action jumps: flagged/reported only, no adjustment (SPEC §2).
3. Class imbalance: class_weight='balanced', no resampling (SPEC §5).
4. Deadline for final demo/report: not yet confirmed by Danial.

## Next
Stage 1: data pipeline (load, sort ascending, clean, quality report) + tests.
