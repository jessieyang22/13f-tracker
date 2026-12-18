"""
13F Hedge Fund Tracker

Pulls 13F-HR filings for each fund in funds.csv from the SEC EDGAR API, compares
holdings quarter over quarter, and writes a report on what the funds collectively
bought, sold, and hold.

Usage:
    export SEC_USER_AGENT="Your Name your@email.com"   # required by the SEC
    python tracker.py                        # latest quarter
    python tracker.py --quarter 2026-03-31   # one quarter
    python tracker.py --history 15           # the latest 15 quarters
"""
import argparse
import csv
import json
import os
import sys
import time
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path

import requests
from defusedxml import ElementTree as ET

ROOT = Path(__file__).parent
CACHE = ROOT / ".cache"
TICKER_FILE = ROOT / "data" / "tickers.csv"
SPLIT_RATIOS = {2, 3, 4, 5, 6, 8, 10, 15, 20, 25, 40, 50}

# A trade counts toward the fund-count tables only if it moved at least this much of
# the fund's 13F book, in percentage points. It keeps sub-$1M stubs from counting
# the same as a $1B position.
MATERIAL_PP = 0.1
# Flag a fund when this share of its positions is new and there are at least
# NEW_COUNT_FLAG of them. That usually means a new sleeve or a filing problem.
NEW_SHARE_FLAG, NEW_COUNT_FLAG = 0.4, 25
# Issuers whose share classes are different businesses (tracking stocks), so they
# are not combined. Liberty Media's Formula One, SiriusXM, Braves and Live classes
# all share the 531229 prefix.
NO_COLLAPSE = {"531229"}
# CUSIPs OpenFIGI no longer maps to a U.S. ticker because the company redomiciled or
# renamed. Each was checked against OpenFIGI's security name and Yahoo's price history.
TICKER_OVERRIDES = {
    "G3421J106": "FERG",   # Ferguson plc, now Ferguson Enterprises
    "13645T100": "CP",     # Canadian Pacific, now CPKC
    "44267D107": "HHH",    # Howard Hughes Corp, now Howard Hughes Holdings
    "11271J107": "BN",     # Brookfield Corp
    "G5480U104": "LBTYA",  # Liberty Global class A
    "G5480U120": "LBTYK",  # Liberty Global class C
}
# EDGAR moved 13F values from thousands of dollars to dollars on 2023-01-03.
DOLLARS_FROM = "2023-01-03"

session = requests.Session()


# ── EDGAR access ───────────────────────────────────────────────────────────────
def sec_get(url: str) -> bytes:
    """GET from SEC with caching and the polite rate limit (<10 requests/sec)."""
    CACHE.mkdir(exist_ok=True)
    cached = CACHE / url.replace("https://", "").replace("/", "_")
    # Filing documents never change. Only the submissions index needs refreshing.
    if cached.exists() and "submissions" not in url:
        return cached.read_bytes()
    for attempt in range(4):
        time.sleep(0.15)
        resp = session.get(url, timeout=30)
        if resp.status_code not in (429, 500, 502, 503):
            break
        time.sleep(5 * (attempt + 1))
    resp.raise_for_status()
    cached.write_bytes(resp.content)
    return resp.content


def local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def find_text(root, name: str):
    for el in root.iter():
        if local(el.tag) == name:
            return (el.text or "").strip()
    return None


_filings = {}


def load_filings(cik: int):
    """Return (EDGAR entity name, list of 13F filings) for a CIK, oldest pages included."""
    if cik in _filings:
        return _filings[cik]
    data = json.loads(sec_get(f"https://data.sec.gov/submissions/CIK{cik:010d}.json"))
    out = []

    def add(block):
        for form, period, acc, filed in zip(block["form"], block["reportDate"],
                                            block["accessionNumber"], block["filingDate"]):
            if form.startswith("13F-HR") or form.startswith("13F-NT"):
                out.append({"form": form, "period": period, "acc": acc, "filed": filed})

    add(data["filings"]["recent"])
    for page in data["filings"].get("files", []):
        if page.get("filingTo", "9999") >= "2022-01-01":
            add(json.loads(sec_get(f"https://data.sec.gov/submissions/{page['name']}")))
    _filings[cik] = (data.get("name", ""), out)
    return _filings[cik]


def read_filing(cik: int, accession: str, filed: str) -> dict:
    """Parse one 13F filing: cover page facts plus every information table row."""
    folder = f"https://www.sec.gov/Archives/edgar/data/{cik}/{accession.replace('-', '')}"
    index = json.loads(sec_get(f"{folder}/index.json"))
    names = [f["name"] for f in index["directory"]["item"] if f["name"].lower().endswith(".xml")]
    primary = next((n for n in names if n.lower() == "primary_doc.xml"), None)
    doc = {"rows": [], "entries": None, "total": None, "report_type": "", "amendment_type": "",
           "other_ciks": [], "other_names": [], "filed": filed, "acc": accession}
    if primary:
        cover = ET.fromstring(sec_get(f"{folder}/{primary}"))
        entries, total = find_text(cover, "tableEntryTotal"), find_text(cover, "tableValueTotal")
        doc["entries"] = int(entries) if entries and entries.isdigit() else None
        doc["total"] = int(float(total)) if total else None
        doc["report_type"] = find_text(cover, "reportType") or ""
        doc["amendment_type"] = (find_text(cover, "amendmentType") or "").upper()
        for om in cover.iter():
            if local(om.tag) == "otherManager":
                c, n = find_text(om, "cik"), find_text(om, "name")
                if c and c.isdigit():
                    doc["other_ciks"].append(int(c))
                    doc["other_names"].append(n or c)
    for xml_name in names:
        if xml_name == primary:
            continue
        for row in ET.fromstring(sec_get(f"{folder}/{xml_name}")).iter():
            if local(row.tag) != "infoTable":
                continue
            f = {local(c.tag): c for c in row}
            amt = {local(c.tag): (c.text or "").strip() for c in f["shrsOrPrnAmt"]}
            put_call = (f["putCall"].text or "").strip().upper() if "putCall" in f else ""
            doc["rows"].append({
                "cusip": f["cusip"].text.strip().upper(),
                "name": f["nameOfIssuer"].text.strip(),
                "shares": int(float(amt.get("sshPrnamt") or 0)),
                "value": int(float(f["value"].text or 0)),
                "kind": put_call or amt.get("sshPrnamtType", "SH"),
            })
    return doc


def filing_checks(doc: dict) -> list:
    """Compare parsed rows against the totals the filer typed on the cover page."""
    notes = []
    if doc["entries"] is not None and doc["entries"] != len(doc["rows"]):
        notes.append(f"{doc['acc']}: cover page says {doc['entries']} rows, parsed {len(doc['rows'])}.")
    raw = sum(r["value"] for r in doc["rows"])
    if doc["total"] and abs(raw - doc["total"]) > 0.01 * doc["total"] + 1000:
        notes.append(f"{doc['acc']}: cover page total {doc['total']:,} vs parsed {raw:,}.")
    return notes


def resolve(cik: int, period: str, cutoff: str = None, follow_notice: bool = True) -> dict:
    """Holdings a fund reported for one quarter, with amendments applied.

    Uses the latest original 13F-HR, then applies 13F-HR/A filings in date order:
    a RESTATEMENT replaces the table and NEW HOLDINGS adds rows to it. A 13F-NT
    (notice) means another manager reports the holdings, so that manager's filing
    is used. Filings dated after `cutoff` are ignored, which is how the track
    record avoids look-ahead.
    """
    entity, filings = load_filings(cik)
    fl = [f for f in filings if f["period"] == period and (cutoff is None or f["filed"] <= cutoff)]
    originals = sorted((f for f in fl if f["form"] == "13F-HR"), key=lambda f: f["filed"])
    if not originals:
        notices = [f for f in fl if f["form"].startswith("13F-NT")]
        if not notices:
            return {"missing": f"no 13F filing for {quarter_label(period)}"}
        nt = read_filing(cik, notices[-1]["acc"], notices[-1]["filed"])
        if follow_notice:
            for other, other_name in zip(nt["other_ciks"], nt["other_names"]):
                res = resolve(other, period, cutoff, follow_notice=False)
                if "holdings" in res:
                    res["via"] = other_name
                    return res
        who = ", ".join(nt["other_names"]) or "another manager"
        return {"missing": f"filed a 13F notice for {quarter_label(period)} pointing to {who}, "
                           f"which has no 13F-HR for it"}
    base = originals[-1]
    docs = [read_filing(cik, base["acc"], base["filed"])]
    for f in sorted((f for f in fl if f["form"] == "13F-HR/A" and f["filed"] >= base["filed"]),
                    key=lambda f: f["filed"]):
        docs.append(read_filing(cik, f["acc"], f["filed"]))

    rows, notes, used = [], [], []
    for d in docs:
        notes += filing_checks(d)
        scale = 1000 if d["filed"] < DOLLARS_FROM else 1
        scaled = [dict(r, value=r["value"] * scale) for r in d["rows"]]
        if d is docs[0] or d["amendment_type"] == "RESTATEMENT":
            if scaled:
                rows, used = scaled, [d]
        elif scaled:  # NEW HOLDINGS amendment, or an amendment with no type
            rows += scaled
            used.append(d)

    holdings = defaultdict(lambda: {"name": "", "shares": 0, "value": 0})
    options = 0
    for r in rows:
        if r["kind"] != "SH":  # puts, calls, and bond principal amounts
            options += r["kind"] in ("PUT", "CALL")
            continue
        h = holdings[r["cusip"]]
        h["name"] = r["name"]
        h["shares"] += r["shares"]
        h["value"] += r["value"]
    # Some filers report in thousands even after the switch to dollars. A median
    # implied share price under $1 gives that away.
    prices = sorted(h["value"] / h["shares"] for h in holdings.values() if h["shares"])
    if prices and prices[len(prices) // 2] < 1:
        for h in holdings.values():
            h["value"] *= 1000
        notes.append(f"{base['acc']}: values look like thousands of dollars, multiplied by 1,000.")
    return {"holdings": dict(holdings), "entity": entity, "cik": cik, "acc": base["acc"],
            "filed": max(d["filed"] for d in used) if used else base["filed"],
            "amendments": sum(1 for d in docs[1:] if d["rows"]), "options_excluded": options,
            "report_type": docs[0]["report_type"], "notes": notes, "via": None}


# ── CUSIP → ticker via OpenFIGI (free, no key), cached in data/tickers.csv ────
def load_ticker_cache() -> dict:
    if not TICKER_FILE.exists():
        return {}
    with open(TICKER_FILE) as f:
        return {r["cusip"]: r["ticker"] for r in csv.DictReader(f)}


def lookup_tickers(cusips) -> dict:
    """Map CUSIPs to U.S. tickers. Codes starting with a letter are CINS numbers
    (foreign issuers such as CRH or ASML), which OpenFIGI looks up separately."""
    cache = load_ticker_cache()
    cache.update(TICKER_OVERRIDES)
    todo = sorted(set(cusips) - set(cache))
    for i in range(0, len(todo), 10):
        batch = todo[i:i + 10]
        jobs = [{"idType": "ID_CINS" if c[0].isalpha() else "ID_CUSIP", "idValue": c, "exchCode": "US"}
                for c in batch]
        try:
            for _ in range(3):
                resp = requests.post("https://api.openfigi.com/v3/mapping", json=jobs, timeout=30)
                if resp.status_code != 429:
                    break
                time.sleep(60)
            resp.raise_for_status()
        except requests.RequestException as e:
            print(f"  OpenFIGI lookup failed ({e}). Continuing without some tickers.", file=sys.stderr)
            break
        for cusip, result in zip(batch, resp.json()):
            data = result.get("data") or []
            cache[cusip] = data[0].get("ticker", "") if data else ""
        time.sleep(2.5)  # unauthenticated limit: 25 requests/minute
    TICKER_FILE.parent.mkdir(exist_ok=True)
    with open(TICKER_FILE, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["cusip", "ticker"])
        for c in sorted(cache):
            w.writerow([c, cache[c]])
    return {c: cache[c] for c in cusips if cache.get(c)}


def known_tickers() -> dict:
    return {**load_ticker_cache(), **TICKER_OVERRIDES}


# ── Quarter arithmetic ─────────────────────────────────────────────────────────
def prior_quarter(period: str) -> str:
    y, m, _ = map(int, period.split("-"))
    return {3: f"{y - 1}-12-31", 6: f"{y}-03-31", 9: f"{y}-06-30", 12: f"{y}-09-30"}[m]


def next_quarter(period: str) -> str:
    y, m, _ = map(int, period.split("-"))
    return {3: f"{y}-06-30", 6: f"{y}-09-30", 9: f"{y}-12-31", 12: f"{y + 1}-03-31"}[m]


def quarter_label(period: str) -> str:
    y, m, _ = map(int, period.split("-"))
    return f"{y}-Q{m // 3}"


def period_from_label(label: str) -> str:
    y, q = label.split("-Q")
    return {"1": f"{y}-03-31", "2": f"{y}-06-30", "3": f"{y}-09-30", "4": f"{y}-12-31"}[q]


def filing_deadline(period: str) -> date:
    """45 days after quarter end, rolled past weekends and Presidents' Day."""
    d = date.fromisoformat(period) + timedelta(days=45)
    while True:
        presidents_day = d.month == 2 and d.weekday() == 0 and 15 <= d.day <= 21
        if d.weekday() < 5 and not presidents_day:
            return d
        d += timedelta(days=1)


# ── Analysis ───────────────────────────────────────────────────────────────────
def is_split(old: int, new: int) -> bool:
    """True when the share change is an exact stock-split ratio rather than a trade."""
    if old == 0 or new == 0:
        return False
    big, small = max(old, new), min(old, new)
    return big % small == 0 and big // small in SPLIT_RATIOS


def issuer_of(cusip: str) -> str:
    """The first six CUSIP characters identify the issuer, so GOOG and GOOGL, BRK.A and
    BRK.B, or FOX and FOXA collapse to one company."""
    return cusip if cusip[:6] in NO_COLLAPSE else cusip[:6]


def classify(prev: dict, curr: dict, book_prev: float, book_curr: float) -> dict:
    """Return {issuer: change} with share classes collapsed.

    The dollar change prices both quarters' shares at this quarter's price, so it
    measures trading, not price moves. Weight change is that dollar change as a share
    of the fund's average 13F value across the two quarters, in percentage points.
    """
    classes = defaultdict(set)
    for c in set(prev) | set(curr):
        classes[issuer_of(c)].add(c)
    book = (book_prev + book_curr) / 2 or 1
    out = {}
    for issuer, cusips in classes.items():
        prev_at_price = curr_val = prev_sh = curr_sh = 0
        for c in cusips:
            o, n = prev.get(c), curr.get(c)
            os_, ns_ = (o or {}).get("shares", 0), (n or {}).get("shares", 0)
            if n and ns_:
                price = n["value"] / ns_
            elif o and os_:
                price = o["value"] / os_
            else:
                price = 0
            if is_split(os_, ns_):
                os_ = ns_
            prev_at_price += os_ * price
            curr_val += (n or {}).get("value", 0)
            prev_sh += os_
            curr_sh += ns_
        if prev_sh == 0 and curr_sh == 0:
            continue
        before, after = (prev_at_price, curr_val) if prev_at_price and curr_val else (prev_sh, curr_sh)
        if prev_sh == 0:
            action = "NEW"
        elif curr_sh == 0:
            action = "EXIT"
        elif after > before * 1.05:
            action = "ADD"
        elif after < before * 0.95:
            action = "TRIM"
        else:
            continue
        dval = curr_val - prev_at_price
        pp = dval / book * 100
        main = max(cusips, key=lambda c: (curr.get(c) or prev.get(c))["value"])
        out[issuer] = {"action": action, "cusips": sorted(cusips), "main_cusip": main,
                       "name": (curr.get(main) or prev.get(main))["name"],
                       "prev_value": prev_at_price, "curr_value": curr_val,
                       "dollar_change": dval, "weight_change_pp": pp,
                       "material": abs(pp) >= MATERIAL_PP}
    return out


def collapse(holdings: dict) -> dict:
    """{issuer: {"value", "name", "main_cusip"}} for a fund's current holdings."""
    out = {}
    for c, h in holdings.items():
        i = issuer_of(c)
        o = out.setdefault(i, {"value": 0, "name": h["name"], "main_cusip": c, "top": -1})
        o["value"] += h["value"]
        if h["value"] > o["top"]:
            o.update(name=h["name"], main_cusip=c, top=h["value"])
    return out


def build_quarter(quarter: str, funds: list, cutoff: str = None) -> dict:
    prev_q = prior_quarter(quarter)
    result = {"quarter": quarter, "prev": prev_q, "funds": {}, "missing": {}}
    for name, cik in funds:
        curr = resolve(cik, quarter, cutoff)
        prev = resolve(cik, prev_q, cutoff)
        if "missing" in curr or "missing" in prev:
            result["missing"][name] = curr.get("missing") or prev.get("missing")
            continue
        print(f"  {name}" + (f" (via {curr['via']})" if curr["via"] else ""))
        if curr["via"] and not prev["via"]:
            # The fund switched to a parent's report this quarter. The parent's report
            # now includes the fund, so the fair comparison is fund plus parent last quarter.
            parent = resolve(curr["cik"], prev_q, cutoff, follow_notice=False)
            if "holdings" in parent:
                merged = {c: dict(h) for c, h in prev["holdings"].items()}
                for c, h in parent["holdings"].items():
                    m = merged.setdefault(c, {"name": h["name"], "shares": 0, "value": 0})
                    m["shares"] += h["shares"]
                    m["value"] += h["value"]
                prev = dict(prev, holdings=merged)
        book_prev = sum(h["value"] for h in prev["holdings"].values())
        book_curr = sum(h["value"] for h in curr["holdings"].values())
        changes = classify(prev["holdings"], curr["holdings"], book_prev, book_curr)
        held = collapse(curr["holdings"])
        new = [c for c in changes.values() if c["action"] == "NEW"]
        flag = None
        if len(new) >= NEW_COUNT_FLAG and len(new) > NEW_SHARE_FLAG * len(held):
            small = [c for c in new if not c["material"]]
            flag = (f"{len(new)} of {len(held)} positions are new. {len(small)} of them are under "
                    f"{MATERIAL_PP}% of the book (together {sum(c['curr_value'] for c in small) / book_curr:.1%}) "
                    f"and do not count toward consensus.")
        result["funds"][name] = {"cik": cik, "curr": curr, "prev": prev, "book": book_curr,
                                 "book_prev": book_prev, "changes": changes, "held": held, "flag": flag}
    return result


# ── Report ─────────────────────────────────────────────────────────────────────
def fmt_money(v: float) -> str:
    sign = "-" if v < 0 else ""
    v = abs(v)
    if v >= 1e9:
        return f"{sign}${v / 1e9:,.1f}B"
    return f"{sign}${v / 1e6:,.0f}M"


def aggregate(result: dict) -> dict:
    buyers, sellers, holders = defaultdict(list), defaultdict(list), defaultdict(list)
    net_dollar, sum_pp, held_value, names, main_cusip = Counter(), Counter(), Counter(), {}, {}
    new_positions = []
    for fund, r in result["funds"].items():
        for i, h in r["held"].items():
            holders[i].append(fund)
            held_value[i] += h["value"]
            names.setdefault(i, h["name"])
            main_cusip.setdefault(i, (0, h["main_cusip"]))
            if h["value"] > main_cusip[i][0]:
                main_cusip[i] = (h["value"], h["main_cusip"])
        for i, c in r["changes"].items():
            names.setdefault(i, c["name"])
            main_cusip.setdefault(i, (0, c["main_cusip"]))
            net_dollar[i] += c["dollar_change"]
            sum_pp[i] += c["weight_change_pp"]
            if not c["material"]:
                continue
            entry = (fund, c["action"], c["dollar_change"])
            (buyers if c["action"] in ("NEW", "ADD") else sellers)[i].append(entry)
            if c["action"] == "NEW":
                new_positions.append((c["curr_value"] / (r["book"] or 1), fund, i, c["curr_value"]))
    return {"buyers": buyers, "sellers": sellers, "holders": holders, "net_dollar": net_dollar,
            "sum_pp": sum_pp, "held_value": held_value, "names": names,
            "main_cusip": {i: v[1] for i, v in main_cusip.items()}, "new_positions": new_positions}


def consensus(group: dict, n: int = 15) -> list:
    """Rank issuers by number of funds, then by the dollars those funds traded."""
    return sorted(group.items(), key=lambda kv: (-len(kv[1]), -abs(sum(e[2] for e in kv[1]))))[:n]


def write_outputs(result: dict, funds: list) -> Path:
    quarter, prev_q = result["quarter"], result["prev"]
    ql, pl = quarter_label(quarter), quarter_label(prev_q)
    agg = aggregate(result)
    names, held_value = agg["names"], agg["held_value"]
    top_buys, top_sells = consensus(agg["buyers"]), consensus(agg["sellers"])
    by_dollar = sorted(agg["net_dollar"].items(), key=lambda kv: -kv[1])
    by_pp = sorted(agg["sum_pp"].items(), key=lambda kv: -kv[1])
    dollar_buys, dollar_sells = by_dollar[:10], by_dollar[::-1][:10]
    pp_buys, pp_sells = by_pp[:10], by_pp[::-1][:10]
    top_held = sorted(agg["holders"].items(), key=lambda kv: (-len(kv[1]), -held_value[kv[0]]))[:15]
    top_new = sorted(agg["new_positions"], reverse=True)[:15]

    issuers = ({i for i, _ in top_buys + top_sells + top_held + dollar_buys + dollar_sells + pp_buys + pp_sells}
               | {i for _, _, i, _ in top_new})
    print(f"Looking up tickers for {len(issuers)} issuers...")
    cusip_tickers = lookup_tickers([agg["main_cusip"][i] for i in issuers])
    tickers = {i: cusip_tickers.get(agg["main_cusip"][i], "") for i in issuers}

    def label(i):
        t = tickers.get(i)
        return f"**{t}** ({names[i].title()})" if t else names[i].title()

    def fund_list(entries):
        return ", ".join(f"{f} ({a.lower()})" for f, a, _ in entries)

    def counts(i):
        return f"{len(agg['buyers'].get(i, []))} / {len(agg['sellers'].get(i, []))}"

    covered, missing = result["funds"], result["missing"]
    lines = [
        f"# 13F Report: {ql}",
        "",
        f"Holdings changes from {pl} to {ql} for {len(covered)} of the {len(funds)} funds in "
        f"[funds.csv](../funds.csv), from 13F filings on SEC EDGAR. Generated {date.today().isoformat()}.",
        "",
    ]
    for name, why in missing.items():
        lines.append(f"- Not covered: {name}, which {why}.")
    for name, r in covered.items():
        if r["curr"]["via"]:
            lines.append(f"- {name} filed a 13F notice for {ql}. Its holdings are taken from the 13F-HR "
                         f"of {r['curr']['via']} (CIK {r['curr']['cik']}).")
    if missing or any(r["curr"]["via"] for r in covered.values()):
        lines.append("")
    lines += [
        "13F filings are due 45 days after quarter end, so they show positions as of the "
        "quarter's last day, not today. They cover U.S. long equity positions only: no shorts, "
        "no cash, and no non-U.S. holdings. Option rows are excluded below.",
        "",
        "Share classes are combined, so GOOG and GOOGL count as one company. In the fund-count tables a "
        f"trade counts only if it moved at least {MATERIAL_PP}% of that fund's 13F value, and adds or trims "
        "also need a 5% change in the position. Dollar changes price both quarters' shares at this "
        "quarter's price, so they measure trading, not price moves.",
        "",
        "## Consensus buys",
        "Companies the most funds opened or added to.",
        "",
        "| Security | Funds buying | $ bought by them | Who |",
        "|---|---|---|---|",
    ]
    lines += [f"| {label(i)} | {len(e)} | {fmt_money(sum(x[2] for x in e))} | {fund_list(e)} |"
              for i, e in top_buys]
    lines += ["", "## Consensus sells", "Companies the most funds exited or trimmed.", "",
              "| Security | Funds selling | $ sold by them | Who |", "|---|---|---|---|"]
    lines += [f"| {label(i)} | {len(e)} | {fmt_money(-sum(x[2] for x in e))} | {fund_list(e)} |"
              for i, e in top_sells]

    def dollar_table(title, note, rows):
        out = ["", f"## {title}"] + ([note] if note else []) + ["",
               "| Security | Net $ change | Sum of weight changes | Funds buying / selling |", "|---|---|---|---|"]
        return out + [f"| {label(i)} | {fmt_money(agg['net_dollar'][i])} | {agg['sum_pp'][i]:+.1f} pp | {counts(i)} |"
                      for i, _ in rows]

    lines += dollar_table("Biggest net buying in dollars",
                          "All trades across the covered funds, summed in dollars.", dollar_buys)
    lines += dollar_table("Biggest net selling in dollars", "", dollar_sells)
    lines += dollar_table("Biggest weight increases",
                          "Each fund's change in the position as a share of its own 13F value, in "
                          "percentage points, summed across funds. A small fund going 5 points into a "
                          "name counts as much as a large fund doing the same.", pp_buys)
    lines += dollar_table("Biggest weight decreases", "", pp_sells)

    lines += ["", "## Largest new positions", "New positions ranked by share of the fund's 13F value.", "",
              "| Fund | Security | Value | % of portfolio |", "|---|---|---|---|"]
    lines += [f"| {f} | {label(i)} | {fmt_money(v)} | {w:.1%} |" for w, f, i, v in top_new]
    lines += ["", "## Most widely held", "", "| Security | Funds holding | Combined value |", "|---|---|---|"]
    lines += [f"| {label(i)} | {len(h)} | {fmt_money(held_value[i])} |" for i, h in top_held]
    lines += ["", "## Fund summary", "",
              "| Fund | Filed | 13F value | Positions | Top-10 concentration | New | Exits | Trades over "
              f"{MATERIAL_PP}% |", "|---|---|---|---|---|---|---|---|"]
    for fund, r in sorted(covered.items(), key=lambda kv: -kv[1]["book"]):
        values = sorted((h["value"] for h in r["held"].values()), reverse=True)
        total = sum(values) or 1
        acts = Counter(c["action"] for c in r["changes"].values())
        material = sum(c["material"] for c in r["changes"].values())
        lines.append(f"| {fund} | {r['curr']['filed']} | {fmt_money(total)} | {len(values)} | "
                     f"{sum(values[:10]) / total:.0%} | {acts['NEW']} | {acts['EXIT']} | {material} |")

    checks = []
    for fund, r in covered.items():
        if r["flag"]:
            checks.append(f"- **{fund}**: {r['flag']}")
        for side in ("curr", "prev"):
            for note in r[side]["notes"]:
                checks.append(f"- {fund}: {note}")
            if r[side]["amendments"]:
                n = r[side]["amendments"]
                checks.append(f"- {fund}: {n} amendment{'s' if n > 1 else ''} applied to the "
                              f"{quarter_label(quarter if side == 'curr' else prev_q)} filing.")
    lines += ["", "## Data checks", "",
              "Each filing's parsed rows and dollar total are compared with the totals on its cover page. "
              "Funds where most positions are new get flagged, because that usually means a new sleeve "
              "or a filing problem rather than a rebuilt book.", ""]
    if not any("cover page" in c for c in checks):
        checks.insert(0, "- Every filing used here matched its cover page row count and dollar total.")
    lines += checks

    (ROOT / "reports").mkdir(exist_ok=True)
    out = ROOT / "reports" / f"{ql}.md"
    out.write_text("\n".join(lines) + "\n")

    (ROOT / "data").mkdir(exist_ok=True)
    all_tickers = known_tickers()
    with open(ROOT / "data" / f"{ql}_changes.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["fund", "issuer_id", "cusips", "ticker", "issuer", "action", "material",
                    "prev_value_usd", "curr_value_usd", "dollar_change_usd", "weight_change_pp", "last_filed"])
        for fund, r in sorted(covered.items()):
            for i, c in sorted(r["changes"].items()):
                w.writerow([fund, i, " ".join(c["cusips"]), all_tickers.get(agg["main_cusip"].get(i, c["main_cusip"]), ""),
                            c["name"], c["action"], int(c["material"]), round(c["prev_value"]),
                            round(c["curr_value"]), round(c["dollar_change"]), round(c["weight_change_pp"], 4),
                            max(r["curr"]["filed"], r["prev"]["filed"])])
    with open(ROOT / "data" / f"{ql}_funds.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["fund", "cik", "status", "filer_cik", "accession", "filed", "value_usd", "positions",
                    "new", "exits", "material_trades", "flag"])
        for name, cik in funds:
            if name in missing:
                w.writerow([name, cik, missing[name], "", "", "", "", "", "", "", "", ""])
                continue
            r = covered[name]
            acts = Counter(c["action"] for c in r["changes"].values())
            w.writerow([name, cik, "covered" + (f" via {r['curr']['via']}" if r["curr"]["via"] else ""),
                        r["curr"]["cik"], r["curr"]["acc"], r["curr"]["filed"], round(r["book"]), len(r["held"]),
                        acts["NEW"], acts["EXIT"], sum(c["material"] for c in r["changes"].values()), r["flag"] or ""])
    print(f"Wrote {out.relative_to(ROOT)}, data/{ql}_changes.csv and data/{ql}_funds.csv")
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--quarter", help="report period end date, e.g. 2026-06-30")
    parser.add_argument("--history", type=int, default=1, help="also rebuild this many quarters back")
    args = parser.parse_args()

    user_agent = os.environ.get("SEC_USER_AGENT")
    if not user_agent:
        sys.exit('Set SEC_USER_AGENT to "Your Name your@email.com" (the SEC requires a contact).')
    session.headers["User-Agent"] = user_agent

    with open(ROOT / "funds.csv") as f:
        funds = [(row["name"], int(row["cik"])) for row in csv.DictReader(f)]

    print("Fetching filing lists...")
    latest = Counter()
    for _, cik in funds:
        periods = [f["period"] for f in load_filings(cik)[1] if f["form"] == "13F-HR"]
        if periods:
            latest[max(periods)] += 1
    quarter = args.quarter or latest.most_common(1)[0][0]
    quarters = [quarter]
    for _ in range(args.history - 1):
        quarters.append(prior_quarter(quarters[-1]))
    for q in reversed(quarters):
        print(f"Quarter: {quarter_label(q)} (vs {quarter_label(prior_quarter(q))})")
        write_outputs(build_quarter(q, funds), funds)


if __name__ == "__main__":
    main()
