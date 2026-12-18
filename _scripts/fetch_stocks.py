#!/usr/bin/env python3
"""Download daily prices for every ticker in tickers.csv and save them for the
Stock Signals page.

Writes one small JSON file per ticker to projects/stocks/data/<SYMBOL>.json and a
list of all of them to projects/stocks/data/index.json. The page reads those files
and works out every signal in the browser.

Run by .github/workflows/stocks.yml after each US market close. To run it yourself:
    pip install yfinance pandas
    python _scripts/fetch_stocks.py
"""

import csv
import datetime as dt
import json
import sys
import time
from pathlib import Path

import pandas as pd
import yfinance as yf

ROOT = Path(__file__).resolve().parent.parent
TICKERS = Path(__file__).resolve().parent / "tickers.csv"
OUT = ROOT / "projects" / "stocks" / "data"
YEARS = 6          # the page shows up to 5 years; the extra year warms up the 200-day average
MIN_ROWS = 300     # skip a ticker with less history than this


def load_tickers():
    with TICKERS.open(newline="") as f:
        return [row for row in csv.DictReader(f) if row["symbol"].strip()]


def clean(frame):
    """Keep the High / Low / Close columns and drop days with no close."""
    if frame is None or frame.empty or "Close" not in frame:
        return None
    frame = frame[["High", "Low", "Close"]].dropna(subset=["Close"])
    frame = frame[frame["Close"] > 0]
    return frame if len(frame) >= MIN_ROWS else None


def download(symbols, start):
    """Download all symbols in one batch, then retry any that came back empty one at a time."""
    frames = {}
    batch = yf.download(symbols, start=start, interval="1d", auto_adjust=True,
                        group_by="ticker", progress=False, threads=True)
    for sym in symbols:
        try:
            sub = batch[sym] if isinstance(batch.columns, pd.MultiIndex) else batch
        except KeyError:
            sub = None
        frames[sym] = clean(sub)

    for sym in [s for s, f in frames.items() if f is None]:
        for attempt in range(3):
            time.sleep(2 + attempt * 3)
            try:
                frames[sym] = clean(yf.Ticker(sym).history(start=start, interval="1d", auto_adjust=True))
            except Exception as err:  # network hiccups, rate limits
                print(f"  {sym}: attempt {attempt + 1} failed ({err})")
            if frames[sym] is not None:
                break
    return frames


def digits(price):
    return 4 if price < 5 else 2


def to_json(sym, name, frame):
    places = digits(float(frame["Close"].iloc[-1]))
    r = lambda s: [round(float(x), places) for x in s]
    return {
        "s": sym,
        "n": name,
        "t": [d.strftime("%Y-%m-%d") for d in frame.index],
        "c": r(frame["Close"]),
        "h": r(frame["High"].fillna(frame["Close"])),
        "l": r(frame["Low"].fillna(frame["Close"])),
    }


def main():
    tickers = load_tickers()
    symbols = [t["symbol"] for t in tickers]
    start = (dt.date.today() - dt.timedelta(days=round(365.25 * YEARS))).isoformat()
    print(f"Downloading {len(symbols)} tickers since {start}")

    frames = download(symbols, start)
    OUT.mkdir(parents=True, exist_ok=True)

    index, failed = [], []
    for t in tickers:
        sym, path = t["symbol"], OUT / f"{t['symbol']}.json"
        frame = frames.get(sym)
        if frame is not None:
            data = to_json(sym, t["name"], frame)
            path.write_text(json.dumps(data, separators=(",", ":")))
        elif path.exists():
            failed.append(sym)
            data = json.loads(path.read_text())   # keep yesterday's file
        else:
            failed.append(sym)
            continue
        c = data["c"]
        index.append({"s": sym, "n": t["name"], "g": t["group"], "date": data["t"][-1],
                      "last": c[-1], "chg": round(c[-1] / c[-2] - 1, 5)})

    (OUT / "index.json").write_text(json.dumps(
        {"updated": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "tickers": index},
        separators=(",", ":")))

    print(f"Wrote {len(index)} tickers. Failed: {', '.join(failed) or 'none'}")
    if len(failed) > len(symbols) // 2:
        sys.exit("More than half the tickers failed to download")


if __name__ == "__main__":
    main()
