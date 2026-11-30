"""QUA-990: fetch yfinance daily OHLCV (adjusted) for current S&P 500 names plus ETFs/indices. Cache to parquet."""
import io, sys, time, urllib.request, pandas as pd, yfinance as yf
OUT = "research/data_cache/qua990"
import os; os.makedirs(OUT, exist_ok=True)
req = urllib.request.Request("https://en.wikipedia.org/wiki/List_of_S%26P_500_companies", headers={"User-Agent": "Mozilla/5.0"})
t = pd.read_html(io.StringIO(urllib.request.urlopen(req).read().decode()))[0]
syms = sorted(set(t.Symbol.str.replace(".", "-", regex=False)))
sector = dict(zip(t.Symbol.str.replace(".", "-", regex=False), t["GICS Sector"]))
pd.Series(sector).to_csv(f"{OUT}/sector.csv")
def grab(tk, name):
    frames = []
    for i in range(0, len(tk), 100):
        for attempt in range(3):
            try:
                d = yf.download(tk[i:i+100], start="1999-06-01", end="2024-12-31", auto_adjust=True, progress=False, threads=True)
                if len(d): frames.append(d); break
            except Exception as e: print("retry", e)
            time.sleep(5)
        time.sleep(2)
    d = pd.concat(frames, axis=1)
    d.to_pickle(f"{OUT}/{name}.pkl"); print(name, d.shape)
grab(["SPY","QQQ","IWM","TLT","IEF","HYG","LQD","GLD","^VIX","VUSTX","VWEHX","XLE","XLU","XLP","XLK","XLF","XLV","XLY","XLI","XLB"], "etf")
grab(syms, "sp500")
