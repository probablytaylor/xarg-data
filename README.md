# xarg-data
Public market prices for the xarg backtests, from Dukascopy.

## The main set: bid + ask for every market
Run **Actions → Fetch prices**. It downloads every market in `tools/markets.py` (gold, silver, oil, five stock
indices and twelve forex pairs), 2014 onwards, and keeps going by itself in rounds until nothing is left.
Every finished file is saved straight away, so a stopped run loses almost nothing; run it again to resume.

- `data/h1/<MARKET>/<MARKET>-<YEAR>.xz`: hourly candles, one file per year
- `data/m1/<MARKET>/<YEAR>/<MARKET>-<YYYY-MM-DD>.xz`: 1-minute candles, one file per week-sized part of a month
  (days 1-7, 8-14, 15-21, 22-end; the date in the name is the part's first day)

Each file holds bid and ask open/high/low/close plus both volumes. `tools/m1.py` reads and writes the format.
Times are UTC. A file with no candles means the market has no prices for that period.

## Older files
`data/cache/` (raw 1-minute BID files: GBP/USD 2014-2026, EUR/USD 2014-2015) and `data/hours/` (hourly BID CSVs)
were fetched by the older tools (`dukascopy.py`, `fetch_month.py`, `fetch_hours.py`).
