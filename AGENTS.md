# Rules for AI agents working on this repo
Primary spec: docs/SPEC.md (read it fully before any task).

HARD RULES
1. Work on ONE stage at a time. Stop at the end of the stage and wait for my approval.
2. Raw data in data/raw/ is read-only. Never edit, delete or overwrite it.
3. Raw files are sorted newest-first. ALWAYS sort ascending by date per ticker before any computation.
4. Features at date t use only data up to and including t. Labels are the only place future data is allowed, and label code is separate from feature code.
5. Splits are chronological by calendar date, with a 5-trading-session embargo at each boundary. Never shuffle.
6. Fit scalers/resamplers on the training split only.
7. Do not change thresholds (2% / 5%), the 5-session window, or split dates without asking me.
8. Never invent data, results or references. If something is missing, say so.
9. Do not add libraries or features that are not in the spec. Plain HTML/JS + Plotly for the frontend, no React.
10. Every stage ends with tests (pytest) and a short report in reports/. Label, leakage and split tests are mandatory.
11. Do not run destructive terminal commands or commit/push without asking.
12. Do not call anything "KSE-100" unless a verified KSE-100 file exists. The market feature is the "market proxy" (see SPEC addendum).
13. Do not create files outside the agreed project layout without asking first.