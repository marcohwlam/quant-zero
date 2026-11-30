"""QUA-990: PF-1..PF-4 + beta-matched null on real yfinance data for 6 non-momentum Track A candidates.
IS = 2000-01..2019-12. 2020+ shown only for PF-4 (2022). Null = circular time-shift of the signal against returns
(keeps event counts, run lengths, exposure, cross-section shape; breaks signal/return alignment).
Universe caveat: current S&P 500 constituents (survivorship bias, flagged in each hypothesis)."""
import json, numpy as np, pandas as pd
rng = np.random.default_rng(990)
C = "research/data_cache/qua990"
etf = pd.read_pickle(f"{C}/etf.pkl"); sp = pd.read_pickle(f"{C}/sp500.pkl")
sector = pd.read_csv(f"{C}/sector.csv", index_col=0).iloc[:, 0]
IS = ("2000-01-01", "2019-12-31")
WIN = {"dotcom": ("2000-03-24", "2002-10-09"), "gfc": ("2007-10-09", "2009-03-09"), "2022": ("2022-01-01", "2022-12-31")}

def sharpe(r): r = r.dropna(); return float(r.mean() / r.std() * np.sqrt(252)) if r.std() > 0 else 0.0
def mdd(r): c = (1 + r.fillna(0)).cumprod(); return float((c / c.cummax() - 1).min())
def tot(r): return float((1 + r.fillna(0)).prod() - 1)
def cut(r, a, b): return r.loc[a:b]

def report(name, ret, entries_is, null_fn, beta_ret=None, nperm=300):
    """ret: daily net return series. null_fn(shift)->return series under time-shifted signal."""
    r = ret.loc[IS[0]:IS[1]]
    obs = sharpe(r)
    nulls = np.array([sharpe(null_fn(int(rng.integers(300, len(ret) - 300))).loc[IS[0]:IS[1]]) for _ in range(nperm)])
    out = dict(name=name, is_sharpe=round(obs, 3), is_ann_ret=round(float(r.mean() * 252), 4), is_mdd=round(mdd(r), 3),
               pf1_trades_is=int(entries_is), pf1_div4=round(entries_is / 4, 1), pf1=bool(entries_is / 4 >= 30),
               mdd_dotcom=round(mdd(cut(ret, *WIN["dotcom"])), 3), mdd_gfc=round(mdd(cut(ret, *WIN["gfc"])), 3),
               pf2=bool(mdd(cut(ret, *WIN["dotcom"])) > -0.40 and mdd(cut(ret, *WIN["gfc"])) > -0.40),
               ret_2022=round(tot(cut(ret, *WIN["2022"])), 4), mdd_2022=round(mdd(cut(ret, *WIN["2022"])), 3),
               null_mean=round(float(nulls.mean()), 3), null_p95=round(float(np.percentile(nulls, 95)), 3),
               perm_p=round(float((nulls >= obs).mean()), 3), excess_over_null=round(obs - float(nulls.mean()), 3),
               oos_2020_24_sharpe=round(sharpe(cut(ret, "2020-01-01", "2024-12-31")), 3))
    if beta_ret is not None:
        d = pd.concat([r, beta_ret.loc[IS[0]:IS[1]]], axis=1).dropna(); d.columns = ["y", "x"]
        b = np.cov(d.y, d.x)[0, 1] / d.x.var(); out["beta_to_spy"] = round(float(b), 3)
        out["alpha_resid_sharpe"] = round(sharpe(d.y - b * d.x), 3)
    out["pf4_2022_ok"] = bool(out["ret_2022"] > -0.10)
    print(json.dumps(out)); return out

# ---------- time-series helpers (ETF / index) ----------
def ts_strategy(px, pos, cost_side=0.0001):
    """pos[t] decided at close t, held over t+1. px = close series."""
    r = px.pct_change(); p = pos.shift(1).fillna(0)
    return p * r - p.diff().abs().fillna(0) * cost_side
def ts_run(name, px, pos, hedge_px=None, cost_side=0.0001, spy=None):
    ret = ts_strategy(px, pos, cost_side); n_in = int(((pos.astype(int).diff() == 1) & (pos.index >= IS[0]) & (pos.index <= IS[1])).sum())
    def nf(k): return ts_strategy(px, pd.Series(np.roll(pos.values, k), index=pos.index), cost_side)
    return report(name, ret, n_in, nf, beta_ret=spy)

res = []
cl = etf["Close"]; spy = cl["SPY"].dropna(); spyr = spy.pct_change()
# ---------- D: credit-equity divergence (VWEHX high-yield fund leads SPY) ----------
hy = cl["VWEHX"].dropna(); d = pd.concat([hy, spy], axis=1, keys=["hy", "spy"]).dropna()
gap = d.hy.pct_change(5) - d.spy.pct_change(5)
pos = ((gap > gap.rolling(252).quantile(0.80)) & (d.spy.pct_change(5) < 0)).astype(float)   # credit holding up while SPY falls: SPY catches up
pos = pos.rolling(5).max().fillna(0)  # hold 5 days after signal
res.append(ts_run("D_credit_equity_divergence_SPY", d.spy, pos, spy=spyr))
# ---------- E: monthly opex week (Mon-Fri week containing 3rd Friday) long SPY ----------
idx = spy.index; s = pd.Series(idx, index=idx)
fr = idx[idx.weekday == 4]; third = pd.Series(fr, index=fr).groupby([fr.year, fr.month]).nth(2).values
wk = pd.Series(0.0, index=idx)
for f in third:
    wk.loc[(idx >= f - pd.Timedelta(days=4)) & (idx <= f)] = 1.0
pos = wk.shift(-1).fillna(0)   # known calendar: enter at prior close
res.append(ts_run("E_opex_week_SPY", spy, pos, spy=spyr))
# ---------- F: VIX spike fade ----------
vix = cl["^VIX"].dropna().reindex(spy.index).ffill()
pos = ((vix > 1.25 * vix.rolling(10).mean()) & (vix > 25)).astype(float).rolling(5).max().fillna(0)
res.append(ts_run("F_vix_spike_fade_SPY", spy, pos, spy=spyr))

# ---------- cross-sectional prep ----------
Cl, Op, Vo = sp["Close"], sp["Open"], sp["Volume"]
Cl = Cl.dropna(axis=1, thresh=1500); Op, Vo = Op[Cl.columns], Vo[Cl.columns]
R = Cl.pct_change(); dv = (Cl * Vo).rolling(20).mean().shift(1); okm = (Cl.shift(1) > 5) & (dv > 5e6) & R.notna()
ew = R.where(okm).mean(axis=1); spy_ret = spyr.reindex(R.index)

def xs_book(S, h, cost_side, hedge="ew"):
    """S: signed signal matrix (+1 long, -1 short, 0) formed at close t; enter close t+1, hold h days (returns t+2..t+1+h)."""
    S = S.fillna(0).astype(float)
    def build(Sx):
        pos = Sx.shift(2).rolling(h, min_periods=1).sum() if False else Sx.shift(2).rolling(h, min_periods=1).sum()
        pl, ps = pos.clip(lower=0), (-pos).clip(lower=0)
        wl = pl.div(pl.sum(axis=1).replace(0, np.nan), axis=0).fillna(0); ws = ps.div(ps.sum(axis=1).replace(0, np.nan), axis=0).fillna(0)
        rr = R.fillna(0)
        if hedge == "ew":     # long-only events hedged by -1 x universe EW
            gross = (wl * rr).sum(axis=1) - (wl.sum(axis=1) > 0) * ew.fillna(0)
            turn = wl.diff().abs().sum(axis=1) * cost_side + wl.sum(axis=1).diff().abs().fillna(0) * 0.0001
            return gross - turn.fillna(0)
        gross = ((wl - ws) * rr).sum(axis=1) / 2
        turn = ((wl - ws).diff().abs().sum(axis=1) * cost_side) / 2
        return gross - turn.fillna(0)
    ret = build(S).loc["1999-12-31":]
    ent = ((S != 0).sum(axis=1)); n_is = int(ent.loc[IS[0]:IS[1]].sum())
    def nf(k): return build(pd.DataFrame(np.roll(S.values, k, axis=0), index=S.index, columns=S.columns)).loc["1999-12-31":]
    return ret, n_is, nf

# ---------- A: abnormal-volume spike drift (event; long spike stocks, hedged with universe EW) ----------
vr = Vo / Vo.rolling(20).mean().shift(1)
SA = ((vr > 3.0) & okm & (R.abs() < 0.10)).astype(float)    # volume spike without a news-sized price move
ret, n, nf = xs_book(SA, 10, 0.0005, hedge="ew"); res.append(report("A_volume_spike_drift_hedged", ret, n, nf, beta_ret=spy_ret, nperm=150))
# ---------- B: sector-adjusted 5d reversal, market-neutral L/S deciles ----------
r5 = Cl.pct_change(5).where(okm); sec = sector.reindex(Cl.columns)
adj = r5 - r5.T.groupby(sec.values).transform("mean").T
rk = adj.rank(axis=1, pct=True)
SB = ((rk < 0.1).astype(float) - (rk > 0.9).astype(float))
SB = SB.where(SB.index.weekday == 4, 0.0)      # form on Fridays only (weekly cohort)
ret, n, nf = xs_book(SB, 5, 0.0005, hedge="ls"); res.append(report("B_sector_adj_5d_reversal_LS", ret, n, nf, beta_ret=spy_ret, nperm=150))
# ---------- C: idiosyncratic gap-down reversal, open->close, hedged with SPY ----------
gp = Op / Cl.shift(1) - 1; spyo = etf["Open"]["SPY"].reindex(R.index); spyg = spyo / spy.reindex(R.index).shift(1) - 1
ig = gp.sub(spyg, axis=0)
ev = (ig < -0.03) & okm & (gp > -0.25)
oc = Cl / Op - 1; spy_oc = etf["Close"]["SPY"].reindex(R.index) / spyo - 1
exc = oc.sub(spy_oc, axis=0).where(ev)
cnt = ev.sum(axis=1)
def c_build(e, cnt_):
    gross = e.mean(axis=1).fillna(0)
    return gross - (cnt_ > 0) * 0.0012
ret = c_build(exc, cnt); n = int(cnt.loc[IS[0]:IS[1]].sum())
res.append(report("C_idio_gap_down_reversal_OC", ret, n, lambda k: pd.Series(np.roll(ret.values, k), index=ret.index) * 0 + c_build(exc.shift(k, axis=0) if False else pd.DataFrame(np.roll(exc.values, k, axis=0), index=exc.index, columns=exc.columns), pd.Series(np.roll(cnt.values, k), index=cnt.index)), beta_ret=spy_ret, nperm=150))
json.dump(res, open("backtests/qua990_pf_verify_2026-11-23.json", "w"), indent=1)
