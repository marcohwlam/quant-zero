"""QUA-1106: annualized vol and SPY beta for TestMomentum (2018-01-01 to 2023-12-31).

Replicates strategies/test_momentum.py: rank 8 ETFs by 252-day trailing return,
hold top 2 equal weight, rebalance daily at close, signal lagged one day.
Costs: 0.05% slippage + $0.005/share (approximated as 0.5bp) per unit turnover.
"""
import json, numpy as np, pandas as pd, yfinance as yf
U = ["SPY","QQQ","IWM","DIA","XLF","XLE","XLK","XLV"]
px = yf.download(U, start="2016-12-01", end="2024-01-01", auto_adjust=True, progress=False)["Close"][U].dropna()
rets = px.pct_change()
mom = px / px.shift(252) - 1
w = pd.DataFrame(0.0, index=px.index, columns=U)
for d, row in mom.dropna().iterrows():
    w.loc[d, row.sort_values(ascending=False).index[:2]] = 0.5
w = w.shift(1)  # trade next day, no look-ahead
turn = w.diff().abs().sum(axis=1).fillna(0)
r = (w * rets).sum(axis=1) - turn * 0.00055
sl = slice("2018-01-01", "2023-12-31")
r, spy = r[sl], rets["SPY"][sl]
vol = float(r.std() * np.sqrt(252))
beta = float(np.cov(r, spy)[0, 1] / spy.var())
sh = float(r.mean() / r.std() * np.sqrt(252))
eq = (1 + r).cumprod(); mdd = float((eq / eq.cummax() - 1).min())
out = {"strategy": "TestMomentum", "period": "2018-01-01 to 2023-12-31",
       "backtest_expected_vol": round(vol, 4), "backtest_spy_beta": round(beta, 3),
       "sharpe": round(sh, 3), "max_drawdown": round(mdd, 4), "n_days": len(r),
       "avg_daily_turnover": round(float(turn[sl].mean()), 4)}
print(json.dumps(out, indent=1))
json.dump(out, open("backtests/TestMomentum_vol_beta_2026-12-11.json", "w"), indent=1)
