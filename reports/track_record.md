# Track record: consensus trades vs. the S&P 500

Generated 2026-12-18 by [score.py](../score.py). Prices are Yahoo Finance adjusted closes through 2026-12-18.

Each quarter takes the 10 companies the most funds bought (or sold), from filings dated on or before the 13F deadline. The basket is equal weighted and held from the first close after that deadline to the first close after the next one, about three months. Excess return is the basket minus SPY over the same days. Hit rate is the share of names that beat SPY. For sells, a negative excess return means the sold names lagged, so the sellers were right.

Two rankings are scored. Fund count is the headline table in each report. Dollars ranks by net dollars traded across all covered funds.

## Summary of finished quarters

| Side | Ranking | Quarters | Avg excess | Median excess | Quarters basket beat SPY | Avg hit rate | t-stat |
|---|---|---|---|---|---|---|---|
| buy | fund count | 14 (2023-Q1 to 2026-Q2) | +2.2% | -0.2% | 7 of 14 | 51% | 0.94 |
| buy | dollars | 14 (2023-Q1 to 2026-Q2) | -1.0% | -0.2% | 7 of 14 | 42% | -0.45 |
| sell | fund count | 14 (2023-Q1 to 2026-Q2) | -0.6% | +1.1% | 8 of 14 | 48% | -0.46 |
| sell | dollars | 14 (2023-Q1 to 2026-Q2) | -1.5% | +0.4% | 8 of 14 | 43% | -1.03 |
| buys minus sells | fund count | 14 | +2.9% | +1.9% | 10 of 14 (buys ahead) | | 1.68 |
| buys minus sells | dollars | 14 | +0.6% | +1.5% | 9 of 14 (buys ahead) | | 0.38 |

A t-stat under 2 means the average could easily be noise. Even a larger one would rest on a few dozen names in a handful of quarters, mostly the same mega caps, so none of this shows skill.

## In progress

The latest quarter's window has not finished. Returns run to 2026-12-18.

| Quarter | Side | Ranking | Entry | Basket so far | SPY so far | Excess so far | Names priced |
|---|---|---|---|---|---|---|---|
| 2026-Q3 | buy | fund count | 2026-11-17 | +5.2% | -0.7% | +5.9% | 10 of 10 |
| 2026-Q3 | sell | fund count | 2026-11-17 | +1.5% | -0.7% | +2.2% | 10 of 10 |
| 2026-Q3 | buy | dollars | 2026-11-17 | +3.4% | -0.7% | +4.2% | 10 of 10 |
| 2026-Q3 | sell | dollars | 2026-11-17 | +0.6% | -0.7% | +1.3% | 9 of 10 |

## Every quarter

| Quarter | Side | Ranking | Funds filed by deadline | Entry | Exit | Basket | SPY | Excess | Hit rate | Names priced |
|---|---|---|---|---|---|---|---|---|---|---|
| 2023-Q1 | buy | fund count | 21 | 2023-05-16 | 2023-08-15 | +14.6% | +8.4% | +6.2% | 50% | 10 of 10 |
| 2023-Q1 | sell | fund count | 21 | 2023-05-16 | 2023-08-15 | +13.8% | +8.4% | +5.5% | 50% | 10 of 10 |
| 2023-Q1 | buy | dollars | 21 | 2023-05-16 | 2023-08-15 | +11.4% | +8.4% | +3.1% | 50% | 10 of 10 |
| 2023-Q1 | sell | dollars | 21 | 2023-05-16 | 2023-08-15 | +13.4% | +8.4% | +5.1% | 50% | 10 of 10 |
| 2023-Q2 | buy | fund count | 22 | 2023-08-15 | 2023-11-15 | +9.5% | +1.9% | +7.6% | 80% | 10 of 10 |
| 2023-Q2 | sell | fund count | 22 | 2023-08-15 | 2023-11-15 | +3.6% | +1.9% | +1.7% | 70% | 10 of 10 |
| 2023-Q2 | buy | dollars | 22 | 2023-08-15 | 2023-11-15 | +0.6% | +1.9% | -1.3% | 40% | 10 of 10 |
| 2023-Q2 | sell | dollars | 22 | 2023-08-15 | 2023-11-15 | -1.6% | +1.9% | -3.5% | 44% | 9 of 10 |
| 2023-Q3 | buy | fund count | 22 | 2023-11-15 | 2024-02-15 | +36.3% | +12.1% | +24.2% | 70% | 10 of 10 |
| 2023-Q3 | sell | fund count | 22 | 2023-11-15 | 2024-02-15 | +15.5% | +12.1% | +3.4% | 50% | 10 of 10 |
| 2023-Q3 | buy | dollars | 22 | 2023-11-15 | 2024-02-15 | +16.5% | +12.1% | +4.4% | 50% | 10 of 10 |
| 2023-Q3 | sell | dollars | 22 | 2023-11-15 | 2024-02-15 | +18.1% | +12.1% | +6.0% | 67% | 9 of 10 |
| 2023-Q4 | buy | fund count | 22 | 2024-02-15 | 2024-05-16 | +6.3% | +5.6% | +0.7% | 50% | 10 of 10 |
| 2023-Q4 | sell | fund count | 22 | 2024-02-15 | 2024-05-16 | +3.6% | +5.6% | -2.0% | 40% | 10 of 10 |
| 2023-Q4 | buy | dollars | 22 | 2024-02-15 | 2024-05-16 | -0.5% | +5.6% | -6.1% | 40% | 10 of 10 |
| 2023-Q4 | sell | dollars | 22 | 2024-02-15 | 2024-05-16 | -5.2% | +5.6% | -10.9% | 10% | 10 of 10 |
| 2024-Q1 | buy | fund count | 22 | 2024-05-16 | 2024-08-15 | +1.5% | +4.9% | -3.4% | 30% | 10 of 10 |
| 2024-Q1 | sell | fund count | 22 | 2024-05-16 | 2024-08-15 | +5.4% | +4.9% | +0.5% | 40% | 10 of 10 |
| 2024-Q1 | buy | dollars | 22 | 2024-05-16 | 2024-08-15 | +0.2% | +4.9% | -4.7% | 30% | 10 of 10 |
| 2024-Q1 | sell | dollars | 22 | 2024-05-16 | 2024-08-15 | +7.0% | +4.9% | +2.0% | 60% | 10 of 10 |
| 2024-Q2 | buy | fund count | 24 | 2024-08-15 | 2024-11-15 | +16.5% | +6.2% | +10.3% | 60% | 10 of 10 |
| 2024-Q2 | sell | fund count | 24 | 2024-08-15 | 2024-11-15 | +9.4% | +6.2% | +3.2% | 60% | 10 of 10 |
| 2024-Q2 | buy | dollars | 24 | 2024-08-15 | 2024-11-15 | +10.3% | +6.2% | +4.1% | 60% | 10 of 10 |
| 2024-Q2 | sell | dollars | 24 | 2024-08-15 | 2024-11-15 | +8.4% | +6.2% | +2.2% | 50% | 10 of 10 |
| 2024-Q3 | buy | fund count | 23 | 2024-11-15 | 2025-02-18 | +12.3% | +4.7% | +7.5% | 60% | 10 of 10 |
| 2024-Q3 | sell | fund count | 23 | 2024-11-15 | 2025-02-18 | +8.3% | +4.7% | +3.5% | 60% | 10 of 10 |
| 2024-Q3 | buy | dollars | 23 | 2024-11-15 | 2025-02-18 | +15.3% | +4.7% | +10.6% | 60% | 10 of 10 |
| 2024-Q3 | sell | dollars | 23 | 2024-11-15 | 2025-02-18 | +7.4% | +4.7% | +2.7% | 50% | 8 of 10 |
| 2024-Q4 | buy | fund count | 21 | 2025-02-18 | 2025-05-16 | -3.7% | -2.5% | -1.1% | 30% | 10 of 10 |
| 2024-Q4 | sell | fund count | 21 | 2025-02-18 | 2025-05-16 | -4.3% | -2.5% | -1.7% | 40% | 10 of 10 |
| 2024-Q4 | buy | dollars | 21 | 2025-02-18 | 2025-05-16 | -2.4% | -2.5% | +0.1% | 40% | 10 of 10 |
| 2024-Q4 | sell | dollars | 21 | 2025-02-18 | 2025-05-16 | -3.5% | -2.5% | -1.0% | 40% | 10 of 10 |
| 2025-Q1 | buy | fund count | 23 | 2025-05-16 | 2025-08-15 | +11.7% | +8.6% | +3.1% | 80% | 10 of 10 |
| 2025-Q1 | sell | fund count | 23 | 2025-05-16 | 2025-08-15 | +12.2% | +8.6% | +3.6% | 70% | 10 of 10 |
| 2025-Q1 | buy | dollars | 23 | 2025-05-16 | 2025-08-15 | +8.1% | +8.6% | -0.5% | 44% | 9 of 10 |
| 2025-Q1 | sell | dollars | 23 | 2025-05-16 | 2025-08-15 | +9.6% | +8.6% | +0.9% | 60% | 10 of 10 |
| 2025-Q2 | buy | fund count | 22 | 2025-08-15 | 2025-11-17 | -0.5% | +3.7% | -4.2% | 30% | 10 of 10 |
| 2025-Q2 | sell | fund count | 22 | 2025-08-15 | 2025-11-17 | -1.6% | +3.7% | -5.4% | 30% | 10 of 10 |
| 2025-Q2 | buy | dollars | 22 | 2025-08-15 | 2025-11-17 | -3.3% | +3.7% | -7.0% | 20% | 10 of 10 |
| 2025-Q2 | sell | dollars | 22 | 2025-08-15 | 2025-11-17 | -3.3% | +3.7% | -7.1% | 30% | 10 of 10 |
| 2025-Q3 | buy | fund count | 22 | 2025-11-17 | 2026-02-18 | +0.9% | +3.4% | -2.5% | 50% | 10 of 10 |
| 2025-Q3 | sell | fund count | 22 | 2025-11-17 | 2026-02-18 | -3.8% | +3.4% | -7.2% | 30% | 10 of 10 |
| 2025-Q3 | buy | dollars | 22 | 2025-11-17 | 2026-02-18 | +9.4% | +3.4% | +6.0% | 60% | 10 of 10 |
| 2025-Q3 | sell | dollars | 22 | 2025-11-17 | 2026-02-18 | +3.4% | +3.4% | +0.0% | 40% | 10 of 10 |
| 2025-Q4 | buy | fund count | 21 | 2026-02-18 | 2026-05-18 | +5.8% | +7.9% | -2.1% | 40% | 10 of 10 |
| 2025-Q4 | sell | fund count | 21 | 2026-02-18 | 2026-05-18 | +0.9% | +7.9% | -7.0% | 30% | 10 of 10 |
| 2025-Q4 | buy | dollars | 21 | 2026-02-18 | 2026-05-18 | +1.8% | +7.9% | -6.1% | 10% | 10 of 10 |
| 2025-Q4 | sell | dollars | 21 | 2026-02-18 | 2026-05-18 | -2.1% | +7.9% | -10.0% | 22% | 9 of 10 |
| 2026-Q1 | buy | fund count | 24 | 2026-05-18 | 2026-08-17 | +3.4% | +4.9% | -1.5% | 30% | 10 of 10 |
| 2026-Q1 | sell | fund count | 24 | 2026-05-18 | 2026-08-17 | +8.8% | +4.9% | +3.9% | 70% | 10 of 10 |
| 2026-Q1 | buy | dollars | 24 | 2026-05-18 | 2026-08-17 | +10.7% | +4.9% | +5.8% | 50% | 10 of 10 |
| 2026-Q1 | sell | dollars | 24 | 2026-05-18 | 2026-08-17 | +5.6% | +4.9% | +0.7% | 50% | 10 of 10 |
| 2026-Q2 | buy | fund count | 23 | 2026-08-17 | 2026-11-17 | -18.5% | -5.0% | -13.5% | 50% | 10 of 10 |
| 2026-Q2 | sell | fund count | 23 | 2026-08-17 | 2026-11-17 | -15.8% | -5.0% | -10.8% | 30% | 10 of 10 |
| 2026-Q2 | buy | dollars | 23 | 2026-08-17 | 2026-11-17 | -27.0% | -5.0% | -22.0% | 40% | 10 of 10 |
| 2026-Q2 | sell | dollars | 23 | 2026-08-17 | 2026-11-17 | -13.7% | -5.0% | -8.7% | 30% | 10 of 10 |
| 2026-Q3 (in progress) | buy | fund count | 24 | 2026-11-17 | 2026-12-18 | +5.2% | -0.7% | +5.9% | 80% | 10 of 10 |
| 2026-Q3 (in progress) | sell | fund count | 24 | 2026-11-17 | 2026-12-18 | +1.5% | -0.7% | +2.2% | 70% | 10 of 10 |
| 2026-Q3 (in progress) | buy | dollars | 24 | 2026-11-17 | 2026-12-18 | +3.4% | -0.7% | +4.2% | 80% | 10 of 10 |
| 2026-Q3 (in progress) | sell | dollars | 24 | 2026-11-17 | 2026-12-18 | +0.6% | -0.7% | +1.3% | 56% | 9 of 10 |

Name-level returns are in [data/track_record_names.csv](../data/track_record_names.csv).
