#!/usr/bin/env python3
"""Lädt Tageskurse (2 Jahre) für alle Werte aus tickers.json und schreibt data.json.

Nutzung:
  python trends/fetch_data.py          # echte Daten via yfinance (Yahoo Finance)
  python trends/fetch_data.py --demo   # synthetische Demo-Daten (nur zum Testen)

Die Kennzahlen (Renditen, SMA, RSI, Trend-Score, Signale) berechnet trends.html im Browser.
"""
import json
import math
import random
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
TICKERS = json.loads((HERE / "tickers.json").read_text(encoding="utf-8"))
OUT = HERE / "data.json"


def sig(x: float) -> float:
    """Auf 6 signifikante Stellen runden, um die Datei klein zu halten."""
    if x == 0 or not math.isfinite(x):
        return x
    return round(x, max(0, 5 - int(math.floor(math.log10(abs(x))))))


def fetch_real():
    import yfinance as yf

    symbols = [t["symbol"] for t in TICKERS]
    df = yf.download(symbols, period="2y", interval="1d", auto_adjust=True,
                     group_by="ticker", threads=True, progress=False)
    out = []
    for t in TICKERS:
        try:
            s = df[t["symbol"]]["Close"].dropna()
        except KeyError:
            print(f"WARN: keine Daten für {t['symbol']}", file=sys.stderr)
            continue
        if len(s) < 60:
            print(f"WARN: zu wenig Daten für {t['symbol']} ({len(s)})", file=sys.stderr)
            continue
        out.append({**t,
                    "dates": [d.strftime("%Y-%m-%d") for d in s.index],
                    "close": [sig(float(v)) for v in s.values]})
    return out


def fetch_demo():
    rnd = random.Random(42)
    end = date.today()
    days, d = [], end - timedelta(days=730)
    while d <= end:
        if d.weekday() < 5:
            days.append(d.strftime("%Y-%m-%d"))
        d += timedelta(days=1)
    out = []
    for t in TICKERS:
        drift = rnd.gauss(0.0004, 0.0008)
        vol = 0.008 if t["group"] == "Rohstoffe & Anleihen" else (0.012 if t["type"] == "ETF" else 0.02)
        p, closes = rnd.uniform(20, 500), []
        regime_len, regime = 0, 0.0
        for _ in days:
            if regime_len <= 0:
                regime_len, regime = rnd.randint(40, 160), rnd.gauss(0, 0.0012)
            regime_len -= 1
            p *= math.exp(drift + regime + rnd.gauss(0, vol))
            closes.append(sig(p))
        out.append({**t, "dates": days, "close": closes})
    return out


def main():
    demo = "--demo" in sys.argv
    tickers = fetch_demo() if demo else fetch_real()
    if not demo and len(tickers) < len(TICKERS) // 2:
        sys.exit(f"Abbruch: nur {len(tickers)} von {len(TICKERS)} Werten geladen – data.json bleibt unverändert.")
    payload = {"generated": datetime.now(timezone.utc).isoformat(timespec="minutes"),
               "demo": demo, "tickers": tickers}
    OUT.write_text(json.dumps(payload, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    print(f"{len(tickers)} Werte nach {OUT} geschrieben (demo={demo}).")


if __name__ == "__main__":
    main()
