"""
Track record: did the funds' consensus trades beat the S&P 500 after the data went public?

For each quarter in data/, takes the 10 most-bought and 10 most-sold companies, holds
each equally weighted from the first close after the 13F deadline (the first day
anyone could act on the filings) to the first close after the next quarter's deadline,
and compares that with SPY over the same days. Prices are Yahoo Finance adjusted
closes, so dividends are included.

Only filings dated on or before the deadline feed the signal, so late filers and
later amendments cannot leak into it.

Usage:
    python score.py        # reads data/*_changes.csv, writes data/track_record*.csv
                           # and reports/track_record.md
"""
import csv
import json
import statistics
import sys
import time
from collections import defaultdict
from datetime import date, datetime, timezone
from pathlib import Path

import requests

import tracker

ROOT = Path(__file__).parent
TOP_N = 10
BENCH = "SPY"
START = "2023-01-01"


# ── Signals ────────────────────────────────────────────────────────────────────
def load_signals(label: str) -> dict:
    """Top consensus buys and sells for one quarter, built from its changes file."""
    deadline = tracker.filing_deadline(tracker.period_from_label(label)).isoformat()
    with open(ROOT / "data" / f"{label}_changes.csv") as f:
        rows = [r for r in csv.DictReader(f) if r["last_filed"] <= deadline]
    funds = {r["fund"] for r in rows}
    info, buyers, sellers, net = {}, defaultdict(list), defaultdict(list), defaultdict(float)
    for r in rows:
        i = r["issuer_id"]
        info.setdefault(i, {"issuer": r["issuer"], "cusips": r["cusips"].split(), "ticker": r["ticker"]})
        if r["ticker"] and not info[i]["ticker"]:
            info[i]["ticker"] = r["ticker"]
        d = float(r["dollar_change_usd"])
        net[i] += d
        if r["material"] == "1":
            (buyers if r["action"] in ("NEW", "ADD") else sellers)[i].append(d)

    def by_count(group):
        return sorted(group, key=lambda i: (-len(group[i]), -abs(sum(group[i]))))[:TOP_N]

    return {
        "deadline": deadline, "funds": len(funds), "info": info,
        "lists": {
            ("buy", "fund count"): [(i, len(buyers[i]), sum(buyers[i])) for i in by_count(buyers)],
            ("sell", "fund count"): [(i, len(sellers[i]), sum(sellers[i])) for i in by_count(sellers)],
            ("buy", "dollars"): [(i, len(buyers[i]), net[i])
                                 for i in sorted(net, key=lambda i: -net[i])[:TOP_N]],
            ("sell", "dollars"): [(i, len(sellers[i]), net[i])
                                  for i in sorted(net, key=lambda i: net[i])[:TOP_N]],
        },
    }


# ── Prices ─────────────────────────────────────────────────────────────────────
def yahoo_symbol(ticker: str) -> str:
    return ticker.replace("/", "-").replace(".", "-")


def prices(ticker: str) -> list:
    """[(date, adjusted close)] from Yahoo's chart API, cached for the day."""
    sym = yahoo_symbol(ticker)
    tracker.CACHE.mkdir(exist_ok=True)
    cached = tracker.CACHE / f"yahoo_{sym}_{date.today().isoformat()}.json"
    if cached.exists():
        raw = json.loads(cached.read_text())
    else:
        p1 = int(datetime.fromisoformat(START).replace(tzinfo=timezone.utc).timestamp())
        url = (f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}"
               f"?period1={p1}&period2={int(time.time())}&interval=1d&events=div,splits")
        raw = None
        for attempt in range(3):
            resp = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=30)
            if resp.status_code == 404:
                raw = {}
                break
            if resp.ok:
                raw = resp.json()
                break
            time.sleep(5 * (attempt + 1))
        if raw is None:
            resp.raise_for_status()
        cached.write_text(json.dumps(raw))
        time.sleep(0.4)
    try:
        res = raw["chart"]["result"][0]
        stamps, adj = res["timestamp"], res["indicators"]["adjclose"][0]["adjclose"]
    except (KeyError, IndexError, TypeError):
        return []
    out = []
    for t, p in zip(stamps, adj):
        if p is not None:
            out.append((datetime.fromtimestamp(t, timezone.utc).date().isoformat(), p))
    return out


def first_after(series: list, day: str):
    """First (date, price) strictly after `day`."""
    for d, p in series:
        if d > day:
            return d, p
    return None


def window_return(series: list, start: str, end: str):
    """Return from the first close after `start` to the first close after `end`.
    If the stock stopped trading (acquired or delisted), uses its last close."""
    entry = first_after(series, start)
    if not entry:
        return None
    exit_ = first_after(series, end) or series[-1]
    return entry, exit_, exit_[1] / entry[1] - 1


# ── Main ───────────────────────────────────────────────────────────────────────
def fmt_pct(x):
    return "" if x is None else f"{x:+.1%}"


def main():
    labels = sorted(p.name.split("_")[0] for p in (ROOT / "data").glob("*_changes.csv"))
    if not labels:
        sys.exit("No data/*_changes.csv files. Run tracker.py first.")
    signals = {q: load_signals(q) for q in labels}

    # Fill in tickers the changes files lack (they only carry tickers for report names).
    need = [c for s in signals.values() for lst in s["lists"].values() for i, *_ in lst
            if not s["info"][i]["ticker"] for c in s["info"][i]["cusips"]]
    found = tracker.lookup_tickers(need) if need else {}
    for s in signals.values():
        for i, inf in s["info"].items():
            if not inf["ticker"]:
                inf["ticker"] = next((found[c] for c in inf["cusips"] if c in found), "")

    spy = prices(BENCH)
    last_day = spy[-1][0]
    name_rows, summary = [], []
    for q in labels:
        s = signals[q]
        start = s["deadline"]
        end = tracker.filing_deadline(tracker.next_quarter(tracker.period_from_label(q))).isoformat()
        done = end < last_day
        bench = window_return(spy, start, end)
        if not bench:
            print(f"{q}: window has not started yet, skipped")
            continue
        (entry_d, _), (exit_d, _), spy_ret = bench
        if not done:
            exit_d = last_day
        for (side, method), lst in s["lists"].items():
            rets = []
            for rank, (i, nfunds, dollars) in enumerate(lst, 1):
                inf = s["info"][i]
                r, note = None, ""
                if not inf["ticker"]:
                    note = "no ticker"
                else:
                    wr = window_return(prices(inf["ticker"]), start, end if done else last_day)
                    if not wr:
                        note = "no price"
                    elif wr[0][0] != entry_d:
                        note = f"first price {wr[0][0]}"
                        r = wr[2]
                    else:
                        r = wr[2]
                        if done and wr[1][0] < exit_d:
                            note = f"stopped trading {wr[1][0]}"
                if r is not None:
                    rets.append(r)
                name_rows.append([q, side, method, rank, inf["ticker"], inf["issuer"], nfunds, round(dollars),
                                  entry_d, exit_d, None if r is None else round(r, 4), round(spy_ret, 4),
                                  None if r is None else round(r - spy_ret, 4), note])
            basket = statistics.mean(rets) if rets else None
            hits = sum(r > spy_ret for r in rets)
            summary.append({"quarter": q, "side": side, "method": method, "status": "done" if done else "in progress",
                            "funds": s["funds"], "entry": entry_d, "exit": exit_d, "names": len(lst),
                            "priced": len(rets), "basket": basket, "spy": spy_ret,
                            "excess": None if basket is None else basket - spy_ret,
                            "hit_rate": hits / len(rets) if rets else None})

    with open(ROOT / "data" / "track_record_names.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["quarter", "side", "ranking", "rank", "ticker", "issuer", "funds", "dollar_change_usd",
                    "entry_date", "exit_date", "return", "spy_return", "excess_return", "note"])
        w.writerows(name_rows)
    with open(ROOT / "data" / "track_record.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(summary[0]))
        w.writeheader()
        for row in summary:
            w.writerow({k: round(v, 4) if isinstance(v, float) else v for k, v in row.items()})
    write_markdown(summary, last_day)


def stats(rows):
    xs = [r["excess"] for r in rows if r["excess"] is not None]
    if not xs:
        return None
    sd = statistics.stdev(xs) if len(xs) > 1 else None
    hits = [r["hit_rate"] for r in rows if r["hit_rate"] is not None]
    return {"n": len(xs), "mean": statistics.mean(xs), "median": statistics.median(xs),
            "beat": sum(x > 0 for x in xs), "hit": statistics.mean(hits),
            "t": statistics.mean(xs) / (sd / len(xs) ** 0.5) if sd else None,
            "first": rows[0]["quarter"], "last": rows[-1]["quarter"]}


def write_markdown(summary, last_day):
    done = [r for r in summary if r["status"] == "done"]
    live = [r for r in summary if r["status"] != "done"]
    lines = [
        "# Track record: consensus trades vs. the S&P 500",
        "",
        f"Generated {date.today().isoformat()} by [score.py](../score.py). Prices are Yahoo Finance "
        f"adjusted closes through {last_day}.",
        "",
        f"Each quarter takes the {TOP_N} companies the most funds bought (or sold), from filings dated on or "
        "before the 13F deadline. The basket is equal weighted and held from the first close after that "
        "deadline to the first close after the next one, about three months. Excess return is the basket "
        "minus SPY over the same days. Hit rate is the share of names that beat SPY. For sells, a negative "
        "excess return means the sold names lagged, so the sellers were right.",
        "",
        "Two rankings are scored. Fund count is the headline table in each report. Dollars ranks by net "
        "dollars traded across all covered funds.",
        "",
        "## Summary of finished quarters",
        "",
        "| Side | Ranking | Quarters | Avg excess | Median excess | Quarters basket beat SPY | Avg hit rate | t-stat |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for side in ("buy", "sell"):
        for method in ("fund count", "dollars"):
            st = stats([r for r in done if r["side"] == side and r["method"] == method])
            if not st:
                continue
            t = f"{st['t']:.2f}" if st["t"] is not None else ""
            lines.append(f"| {side} | {method} | {st['n']} ({st['first']} to {st['last']}) | {fmt_pct(st['mean'])} | "
                         f"{fmt_pct(st['median'])} | {st['beat']} of {st['n']} | {st['hit']:.0%} | {t} |")
    for method in ("fund count", "dollars"):
        pairs = {}
        for r in done:
            if r["method"] == method and r["basket"] is not None:
                pairs.setdefault(r["quarter"], {})[r["side"]] = r["basket"]
        spread = [{"quarter": q, "excess": v["buy"] - v["sell"], "hit_rate": None}
                  for q, v in sorted(pairs.items()) if len(v) == 2]
        xs = [r["excess"] for r in spread]
        if len(xs) > 1:
            t = statistics.mean(xs) / (statistics.stdev(xs) / len(xs) ** 0.5)
            lines.append(f"| buys minus sells | {method} | {len(xs)} | {fmt_pct(statistics.mean(xs))} | "
                         f"{fmt_pct(statistics.median(xs))} | {sum(x > 0 for x in xs)} of {len(xs)} (buys ahead) | | {t:.2f} |")
    lines += [
        "",
        "A t-stat under 2 means the average could easily be noise. Even a larger one would rest on a few "
        "dozen names in a handful of quarters, mostly the same mega caps, so none of this shows skill.",
        "",
    ]
    if live:
        lines += ["## In progress", "",
                  f"The latest quarter's window has not finished. Returns run to {last_day}.", "",
                  "| Quarter | Side | Ranking | Entry | Basket so far | SPY so far | Excess so far | Names priced |",
                  "|---|---|---|---|---|---|---|---|"]
        lines += [f"| {r['quarter']} | {r['side']} | {r['method']} | {r['entry']} | {fmt_pct(r['basket'])} | "
                  f"{fmt_pct(r['spy'])} | {fmt_pct(r['excess'])} | {r['priced']} of {r['names']} |" for r in live]
        lines.append("")
    lines += ["## Every quarter", "",
              "| Quarter | Side | Ranking | Funds filed by deadline | Entry | Exit | Basket | SPY | Excess | Hit rate | Names priced |",
              "|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in summary:
        hit = f"{r['hit_rate']:.0%}" if r["hit_rate"] is not None else ""
        status = "" if r["status"] == "done" else " (in progress)"
        lines.append(f"| {r['quarter']}{status} | {r['side']} | {r['method']} | {r['funds']} | {r['entry']} | "
                     f"{r['exit']} | {fmt_pct(r['basket'])} | {fmt_pct(r['spy'])} | {fmt_pct(r['excess'])} | "
                     f"{hit} | {r['priced']} of {r['names']} |")
    lines += ["", "Name-level returns are in [data/track_record_names.csv](../data/track_record_names.csv)."]
    (ROOT / "reports" / "track_record.md").write_text("\n".join(lines) + "\n")
    print("Wrote reports/track_record.md, data/track_record.csv and data/track_record_names.csv")


if __name__ == "__main__":
    main()
