# 13F Hedge Fund Tracker

Pulls the quarterly 13F filings of 24 hedge funds from SEC EDGAR, works out what each fund bought and sold, and ranks the trades the group agreed on. Then it checks whether copying those trades on the day the filings went public would have beaten the S&P 500.

**Latest report: [2026-Q3](reports/2026-Q3.md)**, positions as of 2026-09-30, filed by 2026-11-16, covering 24 of 24 funds.
**Track record: [reports/track_record.md](reports/track_record.md)**

## Track record

Source: the 15 quarterly reports in [`reports/`](reports/), rebuilt from EDGAR for 2023-Q1 to 2026-Q3, and Yahoo Finance adjusted closes. Each basket holds 10 names, equally weighted, bought at the first close after the 13F deadline and held to the first close after the next deadline. 14 windows have finished, from 2023-05-16 to 2026-11-17.

| Basket | Avg excess vs SPY per quarter | Median | Quarters the basket beat SPY | t-stat |
|---|---|---|---|---|
| Consensus buys (most funds buying) | +2.2% | -0.2% | 7 of 14 | 0.94 |
| Consensus sells (most funds selling) | -0.6% | +1.1% | 8 of 14 | -0.46 |
| Buys minus sells | +2.9% | +1.9% | 10 of 14 (buys ahead of sells) | 1.68 |
| Buys ranked by net dollars | -1.0% | -0.2% | 7 of 14 | -0.45 |

What it shows is mostly noise.

- One quarter carries the buy average. The 2023-Q3 basket beat SPY by 24.2 points, and ARM alone (up 141%) added 12.9 of them. Without that quarter the average is +0.5%.
- No t-stat reaches 2. The lists repeat the same mega caps, and 34 of the 140 buy slots were also on that quarter's sell list. Fourteen quarters describe what happened. They do not show skill.
- 2026-Q3 is in progress. Its consensus buys were 5.9 points ahead of SPY from 2026-11-17 to 2026-12-18, one month into a three month window. The track record page has the latest figure.

Validated: no look-ahead. A fund counts toward a quarter's basket only if every filing behind its trades, amendments included, is dated on or before that quarter's deadline. Between 21 and 24 funds pass each quarter. 7 of the 600 scored name slots had no price (Activision and Janus Henderson were acquired, Qorvo and four Liberty Media tracking stock slots have no mapped ticker) and are left out of their basket.

## What each quarterly report shows

| Section | Question it answers |
|---|---|
| Consensus buys and sells | Which companies did the most funds open, add, trim, or exit? |
| Net buying and selling in dollars | Where did the most money go, regardless of how many funds? |
| Weight increases and decreases | Which trades were biggest relative to each fund's own book? |
| Largest new positions | Which new positions are the biggest bets? |
| Most widely held | Which companies appear in the most portfolios? |
| Fund summary and data checks | Filing date, 13F value, positions, turnover, and anything odd in the filing |

Position-level changes for every quarter are in [`data/`](data/) as CSV.

## Data checks

Source: SEC EDGAR 13F-HR information tables for the 24 funds, 2022-Q4 to 2026-Q3.

- 384 original filings and 19 amendments parsed. Every one matched the row count and dollar total on its own cover page.
- 44 filings still reported values in thousands of dollars after the SEC switched to dollars in January 2023. The parser spots these from a median implied share price under $1 and multiplies by 1,000.
- Share classes are combined by issuer (the first 6 characters of the CUSIP), so GOOG and GOOGL count once. Before this, Alphabet topped the 2026-Q3 sell table twice (GOOGL with 7 funds, GOOG with 6). Combined, 11 funds sold it. Liberty Media tracking stocks stay separate because they are different businesses.
- Pershing Square stopped filing its own 13F after 2026-Q1. Its 13F notices point to its parent, Pershing Square Inc. (CIK 2026053), and the tracker now follows them. The old version dropped Pershing, so the earlier 2026-Q2 and 2026-Q3 reports covered 23 funds. All 15 reports now cover 24 of 24.
- Maverick Capital showed 499 positions with 375 new in 2026-Q3. That is not a parsing error. Its own cover page lists 502 rows, up from 179 in 2026-Q2. 364 of the new positions are each under 0.1% of the book and together make up 2.3% of it. Maverick files a tail like this often (flagged in 8 of the 15 quarters). Trades under 0.1% of a fund's book no longer count toward the fund-count tables, and a fund gets flagged when 25 or more of its positions, and over 40% of them, are new.

## How it works

1. **EDGAR submissions API** lists each fund's filings. The tracker takes the latest 13F-HR for each quarter, then applies amendments in order: a restatement replaces the table and a new-holdings amendment adds to it. A 13F notice is followed to the manager it names.
2. **The information table** (XML) is parsed. Option rows and bond principal amounts are left out.
3. **Each position is classified** as NEW, ADD, TRIM, or EXIT. Adds and trims need a 5% change. Changes that exactly match a stock split ratio are ignored. Dollar changes price both quarters' shares at the current price, so they measure trading, not price moves.
4. **OpenFIGI** maps CUSIPs to tickers. Results are cached in [`data/tickers.csv`](data/tickers.csv).
5. **[score.py](score.py)** builds each quarter's baskets and scores them against SPY.
6. **GitHub Actions** reruns both scripts a few days after each 13F deadline and commits the new report.

## Run it yourself

```bash
pip install -r requirements.txt
export SEC_USER_AGENT="Your Name your@email.com"   # the SEC requires a contact in every request
python tracker.py                                  # latest quarter
python tracker.py --history 15                     # rebuild the last 15 quarters
python score.py                                    # rescore the track record
```

To change the funds tracked, edit [`funds.csv`](funds.csv). A fund's CIK (its SEC ID) is in the URL of its EDGAR page.

## Limitations

- 13Fs show positions as of quarter end and are filed up to 45 days later, so they are stale by the time they are public.
- They cover U.S. listed long equity positions only. Shorts, cash, bonds, non-U.S. holdings, and private investments are not included, so a fund's 13F value is not its AUM.
- Funds can ask for confidential treatment and disclose a position months later. Berkshire did this for three quarters in this sample.
- Yahoo has no prices for companies that were later acquired, so those names drop out of the track record instead of counting at their deal price.

---

*Built by Jessica Yang, Finance and Statistics, University of Florida*
