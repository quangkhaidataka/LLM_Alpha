"""Per-quarter backtest metrics + FF5 alpha with Newey-West HAC t-stat.

Inputs everywhere are daily-frequency portfolio returns (decimal, e.g.
0.001 = 10 bps). Sharpe is annualized with sqrt(252). Annual turnover is
sum(daily turnover) over the window scaled to a 252-day year.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm

ROOT = Path(__file__).resolve().parents[2]
FF5 = ROOT / "data" / "factors" / "ff5_mom_daily.parquet"

ANNUALIZATION = np.sqrt(252.0)
TRADING_DAYS_PER_YEAR = 252


def load_ff5() -> pd.DataFrame:
    ff = pd.read_parquet(FF5)
    ff["date"] = pd.to_datetime(ff.date).dt.normalize()
    return ff[["date", "mkt_rf", "smb", "hml", "rmw", "cma", "rf"]].dropna()


def quarter_metrics(daily: pd.DataFrame) -> dict:
    """Sharpe / MDD / annual turnover / hit rate from a daily-pnl frame.

    Required columns: date, gross_ret, net_ret, turnover.
    Returns metrics computed on net returns.
    """
    if len(daily) == 0:
        return {k: float("nan") for k in
                ("sharpe", "mdd", "ann_turnover", "hit_rate", "mean_ret",
                 "std_ret", "n_days")}

    n = len(daily)
    net = daily.net_ret.values
    mean = float(np.mean(net))
    std = float(np.std(net, ddof=1)) if n > 1 else float("nan")
    sharpe = (mean / std) * ANNUALIZATION if (std and std > 1e-12) else float("nan")
    hit = float((net > 0).mean())
    ann_turn = float(daily.turnover.sum() * TRADING_DAYS_PER_YEAR / n)

    cum = (1.0 + pd.Series(net)).cumprod()
    peak = cum.cummax()
    dd = (peak - cum) / peak
    mdd = float(dd.max())

    return {
        "n_days": int(n),
        "mean_ret": mean,
        "std_ret": std,
        "sharpe": sharpe,
        "mdd": mdd,
        "ann_turnover": ann_turn,
        "hit_rate": hit,
    }


def ff5_alpha_newey_west(daily: pd.DataFrame,
                         ff5: pd.DataFrame,
                         lags: int = 5) -> dict:
    """Regress net_ret_daily on [Mkt-RF, SMB, HML, RMW, CMA] with HAC NW(5).

    For a dollar-neutral L/S portfolio the standard convention is to regress
    the (raw) net portfolio return -- not net_ret minus rf -- since the
    portfolio is self-financing.

    Returns: alpha_bps_per_day, alpha_t_nw, R^2, betas, n_obs.
    """
    df = daily.merge(ff5, on="date", how="left").dropna(
        subset=["net_ret", "mkt_rf", "smb", "hml", "rmw", "cma"]
    )
    if len(df) < 10:
        return {"alpha_bps": float("nan"), "alpha_t": float("nan"),
                "r2": float("nan"), "n_obs": int(len(df))}

    X = df[["mkt_rf", "smb", "hml", "rmw", "cma"]].copy()
    X = sm.add_constant(X)
    y = df.net_ret

    model = sm.OLS(y, X).fit(cov_type="HAC", cov_kwds={"maxlags": lags})
    return {
        "alpha_bps": float(model.params["const"] * 10000.0),
        "alpha_t":   float(model.tvalues["const"]),
        "r2":        float(model.rsquared),
        "n_obs":     int(model.nobs),
        "beta_mkt":  float(model.params["mkt_rf"]),
        "beta_smb":  float(model.params["smb"]),
        "beta_hml":  float(model.params["hml"]),
        "beta_rmw":  float(model.params["rmw"]),
        "beta_cma":  float(model.params["cma"]),
    }
