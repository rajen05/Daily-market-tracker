# Market Tracker

An automated daily tracker for a small basket of assets I follow: Malaysian equities, the ringgit, US equities, gold and Bitcoin. A GitHub Actions job runs every morning, pulls the latest daily closes, stores them in [`data/prices.csv`](data/prices.csv), and regenerates the chart and stats below.

_Last updated: 2026-12-22 03:21 UTC_

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="charts/performance-dark.png">
  <img alt="Line chart of each asset's price over the last 12 months, rebased to 100" src="charts/performance-light.png">
</picture>

| Asset | Last close | Date | 1D | 1M | 1Y | 30D vol (ann.) | Max drawdown (1Y) |
|---|---:|---|---:|---:|---:|---:|---:|
| FBM KLCI | 1,518.27 | 2026-12-22 | +0.57% | -2.46% | -9.16% | 10.3% | -14.77% |
| USD/MYR | 4.18 | 2026-12-22 | -0.05% | +1.69% | +2.59% | 4.7% | -5.11% |
| S&P 500 (SPY) | 731.48 | 2026-12-21 | +0.56% | +6.04% | +8.32% | 26.6% | -11.91% |
| Gold | 3,632.80 | 2026-12-21 | -1.65% | +3.34% | -17.20% | 27.8% | -33.90% |
| Bitcoin | 45,564.96 | 2026-12-22 | -0.65% | -25.50% | -48.51% | 84.3% | -55.62% |

## How the numbers are calculated

- **1D / 1M / 1Y**: change from the last close on or before 1 day, 30 days and 365 days ago.
- **30D vol (ann.)**: standard deviation of daily log returns over the last 30 days, annualised by the number of trading days the asset had in the past year (about 252 for stocks, 365 for Bitcoin).
- **Max drawdown (1Y)**: the largest fall from a running peak over the past 12 months.
- **USD/MYR** is ringgit per US dollar, so a rise means the ringgit weakened.

## How it works

| File | Purpose |
|---|---|
| `tickers.csv` | Assets to track (Yahoo Finance symbols). Add or remove rows here. |
| `tracker.py` | Fetches data, merges it into the CSV, computes stats, draws charts, writes this README. |
| `README.template.md` | Template this README is generated from. Edit this, not `README.md`. |
| `.github/workflows/daily.yml` | Runs the tracker daily at 22:17 UTC and commits any changes. |

On the first run it backfills 12 months of history. After that it pulls the last 10 days each run and newer values overwrite older ones, so a partial bar gets corrected the next day. Bitcoin trades every day, so there is new data on weekends too.

Run it locally:

```bash
pip install -r requirements.txt
python tracker.py
```

Data comes from Yahoo Finance through the unofficial [yfinance](https://github.com/ranaroussi/yfinance) library and is for personal, educational use. Not financial advice.
