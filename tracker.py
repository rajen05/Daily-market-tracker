"""Daily market tracker.

Pulls daily closes from Yahoo Finance, appends them to data/prices.csv,
then rebuilds the performance chart and the stats table in README.md.
"""

import sys
from datetime import datetime, timezone
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).parent
PRICES = ROOT / "data" / "prices.csv"
TICKERS = ROOT / "tickers.csv"
README = ROOT / "README.md"
CHART_DIR = ROOT / "charts"

# Categorical palette, fixed order: slot n always goes to ticker n in tickers.csv
COLORS = {
    "light": ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"],
    "dark": ["#338ced", "#e76624", "#00a888", "#d28e05", "#e24d8b", "#0aac23", "#9887ef", "#eb6263"],
}
THEME = {
    "light": {"bg": "#ffffff", "text": "#1f1f1f", "muted": "#6b6b6b", "grid": "#e6e6e6"},
    "dark": {"bg": "#0d1117", "text": "#efefef", "muted": "#9c9c9c", "grid": "#2a2f36"},
}


def fetch(symbols, period):
    """Return a wide DataFrame (index = date string, one column per symbol)."""
    import yfinance as yf

    frames = {}
    for sym in symbols:
        try:
            hist = yf.Ticker(sym).history(period=period, interval="1d", auto_adjust=True)
        except Exception as exc:  # one bad ticker shouldn't kill the run
            print(f"WARN {sym}: {exc}")
            continue
        if hist.empty:
            print(f"WARN {sym}: no data returned")
            continue
        close = hist["Close"].copy()
        close.index = close.index.strftime("%Y-%m-%d")
        frames[sym] = close[~close.index.duplicated(keep="last")]
    return pd.DataFrame(frames)


def merge(old, new):
    """New values win on overlapping dates (fixes yesterday's partial bar)."""
    if old.empty:
        return new.sort_index()
    return new.combine_first(old).sort_index()


def value_on_or_before(s, date):
    s = s.dropna()
    s = s[s.index <= date]
    return s.iloc[-1] if len(s) else np.nan


def stats(prices, names):
    rows = []
    for sym, name in names.items():
        if sym not in prices:
            continue
        s = prices[sym].dropna()
        if len(s) < 2:
            continue
        idx = pd.to_datetime(s.index)
        s.index = idx
        last_date = idx[-1]
        last = s.iloc[-1]
        d1 = last / s.iloc[-2] - 1
        m1 = last / value_on_or_before(s, last_date - pd.Timedelta(days=30)) - 1
        y1 = last / value_on_or_before(s, last_date - pd.Timedelta(days=365)) - 1
        year = s[s.index > last_date - pd.Timedelta(days=365)]
        obs_per_year = max(len(year), 1)  # ~252 for stocks, ~365 for crypto
        logret = np.log(s).diff().dropna()
        recent = logret[logret.index > last_date - pd.Timedelta(days=30)]
        vol = recent.std() * np.sqrt(obs_per_year) if len(recent) > 2 else np.nan
        drawdown = (year / year.cummax() - 1).min()
        rows.append(
            {
                "name": name,
                "date": last_date.strftime("%Y-%m-%d"),
                "last": last,
                "1d": d1,
                "1m": m1,
                "1y": y1,
                "vol": vol,
                "mdd": drawdown,
            }
        )
    return rows


def pct(x):
    return "n/a" if pd.isna(x) else f"{x:+.2%}"


def plot(prices, names, mode):
    t = THEME[mode]
    palette = COLORS[mode]
    df = prices.copy()
    df.index = pd.to_datetime(df.index)
    df = df[df.index > df.index.max() - pd.Timedelta(days=365)]

    fig, ax = plt.subplots(figsize=(10, 5), dpi=150)
    fig.patch.set_facecolor(t["bg"])
    ax.set_facecolor(t["bg"])

    ends = []
    for i, (sym, name) in enumerate(names.items()):
        if sym not in df:
            continue
        s = df[sym].dropna()
        if s.empty:
            continue
        rebased = s / s.iloc[0] * 100
        color = palette[i % len(palette)]
        ax.plot(rebased.index, rebased.values, color=color, linewidth=2, label=name)
        ends.append((rebased.values[-1], rebased.index[-1], name))

    # Direct labels at line ends, nudged apart so they don't collide
    ends.sort()
    span = ax.get_ylim()[1] - ax.get_ylim()[0]
    gap = span * 0.045
    placed = []
    for y, x, name in ends:
        if placed and y - placed[-1] < gap:
            y = placed[-1] + gap
        placed.append(y)
        ax.annotate(name, xy=(x, y), xytext=(6, 0), textcoords="offset points",
                    va="center", fontsize=9, color=t["text"])

    ax.axhline(100, color=t["muted"], linewidth=1, linestyle=(0, (3, 3)))
    ax.grid(axis="y", color=t["grid"], linewidth=0.8)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(t["grid"])
    ax.tick_params(colors=t["muted"], length=0, labelsize=9)
    ax.set_ylabel("Rebased to 100", color=t["muted"], fontsize=9)
    ax.set_title("Last 12 months, rebased to 100", loc="left", color=t["text"], fontsize=12)
    leg = ax.legend(loc="upper left", frameon=False, fontsize=9, ncol=len(ends))
    for txt in leg.get_texts():
        txt.set_color(t["text"])
    ax.margins(x=0.12)

    fig.tight_layout()
    CHART_DIR.mkdir(exist_ok=True)
    fig.savefig(CHART_DIR / f"performance-{mode}.png", facecolor=t["bg"])
    plt.close(fig)


def write_readme(rows):
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    table = [
        "| Asset | Last close | Date | 1D | 1M | 1Y | 30D vol (ann.) | Max drawdown (1Y) |",
        "|---|---:|---|---:|---:|---:|---:|---:|",
    ]
    for r in rows:
        vol = "n/a" if pd.isna(r["vol"]) else f"{r['vol']:.1%}"
        table.append(
            f"| {r['name']} | {r['last']:,.2f} | {r['date']} | {pct(r['1d'])} | {pct(r['1m'])} "
            f"| {pct(r['1y'])} | {vol} | {pct(r['mdd'])} |"
        )
    template = (ROOT / "README.template.md").read_text()
    README.write_text(template.replace("{{TABLE}}", "\n".join(table)).replace("{{UPDATED}}", now))


def main(fetcher=fetch):
    names = dict(pd.read_csv(TICKERS).values)
    old = pd.read_csv(PRICES, index_col=0, dtype={0: str}) if PRICES.exists() else pd.DataFrame()
    # Backfill 2 years until there's enough history for 1Y stats; after that, a short window is enough
    dates = pd.to_datetime(old.index) if not old.empty else None
    has_year = dates is not None and (dates.max() - dates.min()).days >= 400
    period = "10d" if has_year else "2y"
    new = fetcher(list(names), period)
    if new.empty:
        print("ERROR: no data fetched for any ticker")
        sys.exit(1)

    prices = merge(old, new)
    prices.index.name = "date"
    PRICES.parent.mkdir(exist_ok=True)
    prices.round(6).to_csv(PRICES)

    rows = stats(prices, names)
    for mode in ("light", "dark"):
        plot(prices, names, mode)
    write_readme(rows)
    print(f"Updated {len(rows)} assets, {len(prices)} dates on file")


if __name__ == "__main__":
    main()
