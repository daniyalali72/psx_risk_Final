# Gate B Report — Stage 2 + Stage 3: Features & Labels

Date: 2026-12-10. Status: awaiting Danial's approval. No splits, no models,
no commit/push. Thresholds unchanged (Low <2%, Medium 2–<5%, High ≥5%,
5-session horizon).

## (a) Per-ticker coverage
Longest gap in sessions = largest run of union-calendar trading dates
(all 15 tickers) missing between consecutive rows of the ticker.

| Ticker   | First date   | Last date   |   Rows |   Longest gap (sessions) |   Longest gap (calendar days) |
|:---------|:-------------|:------------|-------:|-------------------------:|------------------------------:|
| DGKC     | 2016-12-13   | 2026-12-09  |   2477 |                        0 |                            11 |
| EFERT    | 2016-12-13   | 2026-12-09  |   2477 |                        0 |                            11 |
| FFC      | 2016-12-13   | 2026-12-09  |   2477 |                        0 |                            11 |
| HBL      | 2016-12-13   | 2026-12-09  |   2477 |                        0 |                            11 |
| HUBC     | 2016-12-13   | 2026-12-09  |   2477 |                        0 |                            11 |
| LUCK     | 2016-12-13   | 2026-12-09  |   2472 |                        5 |                            11 |
| MCB      | 2016-12-13   | 2026-12-09  |   2477 |                        0 |                            11 |
| MEBL     | 2016-12-13   | 2026-12-09  |   2459 |                        2 |                            11 |
| MLCF     | 2016-12-13   | 2026-12-09  |   2477 |                        0 |                            11 |
| OGDC     | 2016-12-13   | 2026-12-09  |   2477 |                        0 |                            11 |
| POL      | 2016-12-13   | 2026-12-09  |   2477 |                        0 |                            11 |
| PPL      | 2016-12-13   | 2026-12-09  |   2477 |                        0 |                            11 |
| SYS      | 2016-12-13   | 2026-12-09  |   2464 |                        2 |                            11 |
| TRG      | 2016-12-13   | 2026-12-09  |   2477 |                        0 |                            11 |
| UBL      | 2016-12-13   | 2026-12-09  |   2477 |                        0 |                            11 |

## (b) Flagged jumps (|daily return| > 10.1%) — 14 total

| Ticker   | Date       |   Previous close |   Close |   Ratio close/prev |
|:---------|:-----------|-----------------:|--------:|-------------------:|
| POL      | 2018-09-17 |           659.2  |  520.09 |             0.789  |
| PPL      | 2018-10-12 |           210.01 |  177.5  |             0.8452 |
| SYS      | 2019-04-18 |           106.07 |   93.06 |             0.8773 |
| PPL      | 2019-10-16 |           136.26 |  114.61 |             0.8411 |
| MEBL     | 2021-09-09 |           154.63 |  136.46 |             0.8825 |
| SYS      | 2022-03-31 |           717.72 |  378.87 |             0.5279 |
| POL      | 2022-09-12 |           420.62 |  376.45 |             0.895  |
| HUBC     | 2022-10-11 |            79.03 |   64.18 |             0.8121 |
| POL      | 2023-09-28 |           439.49 |  389.76 |             0.8868 |
| POL      | 2024-10-09 |           692.88 |  607.26 |             0.8764 |
| LUCK     | 2025-04-28 |          1751.45 |  358.88 |             0.2049 |
| SYS      | 2025-06-02 |           544.1  |  103.4  |             0.19   |
| UBL      | 2025-06-23 |           524.19 |  261.81 |             0.4995 |
| POL      | 2026-10-12 |           764.29 |  673.03 |             0.8806 |

## KSE-100 finding
No verified KSE-100 / index file exists anywhere in the project tree
(`data/raw/` contains only the 15 ticker CSVs). Market features are therefore
the equal-weight **market proxy** across the 15 tickers, named as such in
code and data (`mkt_ret_1d`, `mkt_vol_20`). Nothing is called KSE-100.

## Labels
drop = max(0, (Close_t − min(Low_t+1..t+5)) / Close_t); Low <2%,
Medium 2%–<5%, High ≥5%, with epsilon 1e-12 added before threshold
comparison so exact 2%/5% drops classify as Medium/High. Last 5 rows per
ticker have label −1 (no label). Every row is kept; `label_valid` is False
for no-label rows and rows with a flagged jump inside t+1..t+5.

## Features (ratios/returns only, backward-looking, per ticker)
| Feature | Definition | Lookback (sessions) |
|---|---|---|
| ret_1d/5d/10d/20d | close_t/close_t−N − 1 | N+1 |
| vol_5/10/20 | std (ddof=1) of trailing N daily returns | N+1 |
| drawdown_20/60 | close_t / max(close_t−N+1..t) − 1 | N |
| close_sma5/20/50 | close_t / SMA_N(close) − 1 | N |
| rsi_14 | Wilder RSI(14), valid from session 15 | recursive (flag window capped at 60) |
| volume_ratio_20 | volume_t / mean(volume_t−19..t) | 20 |
| volume_change_5 | volume_t / volume_t−5 − 1 | 6 |
| mkt_ret_1d | market proxy: equal-weight mean ret_1d that date, excluding any ticker jump-flagged that date | 2 |
| mkt_vol_20 | market proxy: trailing 20-date std of cleaned mkt_ret_1d | 21 dates |

Gate B fix (2026-12-10, pre-approval): market-proxy contamination removed —
a ticker's ret_1d is set to missing on dates where it is jump-flagged
(|ret_1d| > 10.1%) before averaging, and mkt_vol_20 is computed from the
cleaned series. Other tickers' rows on jump dates remain valid:
`feature_valid` depends only on feature NaNs and the ticker's own
jump-in-lookback, never on another ticker's jump.

Maximum lookback = 60 sessions (drawdown_60); warm-up is the
first 59 rows per ticker. `feature_valid` is False if any feature is NaN or
a flagged jump lies in [t−59, t]. `valid = label_valid & feature_valid`.
Files: `data/processed/dataset_gate_b.csv` (all 37,119 rows with
flags) and `data/processed/dataset_valid.csv` (35,272 valid rows).

## Exclusions (rows kept, flagged; reasons overlap)
| Reason | Rows |
|---|---|
| No label (last 5 rows per ticker) | 75 |
| Jump inside label window | 70 |
| Warm-up (feature NaN) | 885 |
| Jump inside feature lookback (60 sessions) | 822 |
| Excluded total (not valid) | 1,847 |
| Valid rows | 35,272 |
| Total rows | 37,119 |

## Class distribution — BEFORE exclusions (all 37,044 labelled rows)
### Overall
|   Rows |   Low n |   Low % |   Medium n |   Medium % |   High n |   High % |
|-------:|--------:|--------:|-----------:|-----------:|---------:|---------:|
|  37044 |   16242 |   43.85 |      12452 |      33.61 |     8350 |    22.54 |
### Per ticker
| Ticker   |   Rows |   Low n |   Low % |   Medium n |   Medium % |   High n |   High % |
|:---------|-------:|--------:|--------:|-----------:|-----------:|---------:|---------:|
| DGKC     |   2472 |     818 |   33.09 |        840 |      33.98 |      814 |    32.93 |
| EFERT    |   2472 |    1373 |   55.54 |        763 |      30.87 |      336 |    13.59 |
| FFC      |   2472 |    1452 |   58.74 |        777 |      31.43 |      243 |     9.83 |
| HBL      |   2472 |     973 |   39.36 |        924 |      37.38 |      575 |    23.26 |
| HUBC     |   2472 |    1098 |   44.42 |        894 |      36.17 |      480 |    19.42 |
| LUCK     |   2467 |    1089 |   44.14 |        789 |      31.98 |      589 |    23.88 |
| MCB      |   2472 |    1202 |   48.62 |        914 |      36.97 |      356 |    14.4  |
| MEBL     |   2454 |    1127 |   45.93 |        887 |      36.15 |      440 |    17.93 |
| MLCF     |   2472 |     798 |   32.28 |        789 |      31.92 |      885 |    35.8  |
| OGDC     |   2472 |    1134 |   45.87 |        852 |      34.47 |      486 |    19.66 |
| POL      |   2472 |    1398 |   56.55 |        721 |      29.17 |      353 |    14.28 |
| PPL      |   2472 |    1018 |   41.18 |        853 |      34.51 |      601 |    24.31 |
| SYS      |   2459 |     905 |   36.8  |        919 |      37.37 |      635 |    25.82 |
| TRG      |   2472 |     731 |   29.57 |        684 |      27.67 |     1057 |    42.76 |
| UBL      |   2472 |    1126 |   45.55 |        846 |      34.22 |      500 |    20.23 |
### Per year
|   Year |   Rows |   Low n |   Low % |   Medium n |   Medium % |   High n |   High % |
|-------:|-------:|--------:|--------:|-----------:|-----------:|---------:|---------:|
|   2016 |    210 |     139 |   66.19 |         60 |      28.57 |       11 |     5.24 |
|   2017 |   3723 |    1329 |   35.7  |       1376 |      36.96 |     1018 |    27.34 |
|   2018 |   3675 |    1385 |   37.69 |       1323 |      36    |      967 |    26.31 |
|   2019 |   3703 |    1431 |   38.64 |       1328 |      35.86 |      944 |    25.49 |
|   2020 |   3765 |    1580 |   41.97 |       1206 |      32.03 |      979 |    26    |
|   2021 |   3705 |    1742 |   47.02 |       1280 |      34.55 |      683 |    18.43 |
|   2022 |   3720 |    1642 |   44.14 |       1221 |      32.82 |      857 |    23.04 |
|   2023 |   3690 |    1941 |   52.6  |       1069 |      28.97 |      680 |    18.43 |
|   2024 |   3690 |    1788 |   48.46 |       1191 |      32.28 |      711 |    19.27 |
|   2025 |   3743 |    1876 |   50.12 |       1192 |      31.85 |      675 |    18.03 |
|   2026 |   3420 |    1389 |   40.61 |       1206 |      35.26 |      825 |    24.12 |

## Class distribution — AFTER exclusions (35,272 valid rows)
### Overall
|   Rows |   Low n |   Low % |   Medium n |   Medium % |   High n |   High % |
|-------:|--------:|--------:|-----------:|-----------:|---------:|---------:|
|  35272 |   15380 |    43.6 |      11877 |      33.67 |     8015 |    22.72 |
### Per ticker
| Ticker   |   Rows |   Low n |   Low % |   Medium n |   Medium % |   High n |   High % |
|:---------|-------:|--------:|--------:|-----------:|-----------:|---------:|---------:|
| DGKC     |   2413 |     788 |   32.66 |        812 |      33.65 |      813 |    33.69 |
| EFERT    |   2413 |    1343 |   55.66 |        738 |      30.58 |      332 |    13.76 |
| FFC      |   2413 |    1410 |   58.43 |        760 |      31.5  |      243 |    10.07 |
| HBL      |   2413 |     931 |   38.58 |        912 |      37.8  |      570 |    23.62 |
| HUBC     |   2348 |    1038 |   44.21 |        848 |      36.12 |      462 |    19.68 |
| LUCK     |   2343 |    1020 |   43.53 |        763 |      32.57 |      560 |    23.9  |
| MCB      |   2413 |    1171 |   48.53 |        893 |      37.01 |      349 |    14.46 |
| MEBL     |   2330 |    1085 |   46.57 |        842 |      36.14 |      403 |    17.3  |
| MLCF     |   2413 |     769 |   31.87 |        764 |      31.66 |      880 |    36.47 |
| OGDC     |   2413 |    1092 |   45.25 |        840 |      34.81 |      481 |    19.93 |
| POL      |   2111 |    1196 |   56.66 |        635 |      30.08 |      280 |    13.26 |
| PPL      |   2283 |     939 |   41.13 |        785 |      34.38 |      559 |    24.49 |
| SYS      |   2205 |     837 |   37.96 |        815 |      36.96 |      553 |    25.08 |
| TRG      |   2413 |     708 |   29.34 |        663 |      27.48 |     1042 |    43.18 |
| UBL      |   2348 |    1053 |   44.85 |        807 |      34.37 |      488 |    20.78 |
### Per year
|   Year |   Rows |   Low n |   Low % |   Medium n |   Medium % |   High n |   High % |
|-------:|-------:|--------:|--------:|-----------:|-----------:|---------:|---------:|
|   2017 |   3048 |     993 |   32.58 |       1128 |      37.01 |      927 |    30.41 |
|   2018 |   3550 |    1355 |   38.17 |       1286 |      36.23 |      909 |    25.61 |
|   2019 |   3574 |    1390 |   38.89 |       1275 |      35.67 |      909 |    25.43 |
|   2020 |   3759 |    1578 |   41.98 |       1202 |      31.98 |      979 |    26.04 |
|   2021 |   3640 |    1722 |   47.31 |       1257 |      34.53 |      661 |    18.16 |
|   2022 |   3527 |    1557 |   44.15 |       1168 |      33.12 |      802 |    22.74 |
|   2023 |   3623 |    1893 |   52.25 |       1061 |      29.29 |      669 |    18.47 |
|   2024 |   3626 |    1752 |   48.32 |       1173 |      32.35 |      701 |    19.33 |
|   2025 |   3547 |    1783 |   50.27 |       1126 |      31.75 |      638 |    17.99 |
|   2026 |   3378 |    1357 |   40.17 |       1201 |      35.55 |      820 |    24.27 |

High-risk share: 22.54% of labelled rows before exclusions;
22.72% of valid rows after exclusions.

## Limitations
Small ex-dividend price drops below the 10.1% jump threshold are not
flagged, so they remain in the data and can contribute to features and
downside labels as if they were ordinary market moves.
MEBL, SYS and LUCK have missing-session gaps (longest gaps of 2, 2 and 5
sessions respectively versus the union trading calendar), so some of
their feature and label windows span slightly longer calendar periods
and skip sessions that other tickers traded.
