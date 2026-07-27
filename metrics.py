"""
KQE - metrics.py
Performance metrics
"""

import pandas as pd
import numpy as np


def calculate_cagr(initial_asset: float,
                   final_asset: float,
                   start_date,
                   end_date) -> float:
    years = (end_date - start_date).days / 365.25
    if years <= 0:
        return 0.0
    return ((final_asset / initial_asset) ** (1 / years) - 1) * 100


def calculate_mdd(equity: pd.Series) -> float:
    peak = equity.cummax()
    dd = (equity - peak) / peak
    return dd.min() * 100


def calculate_sharpe(equity: pd.Series,
                     risk_free_rate: float = 0.0) -> float:
    returns = equity.pct_change().dropna()
    if len(returns) < 2:
        return 0.0

    daily_rf = risk_free_rate / 252

    excess = returns - daily_rf

    std = excess.std()

    if std == 0 or np.isnan(std):
        return 0.0

    return np.sqrt(252) * excess.mean() / std


def summary(initial_asset,
            final_asset,
            equity_df,
            trade_df):

    start = equity_df["날짜"].iloc[0]
    end = equity_df["날짜"].iloc[-1]

    cagr = calculate_cagr(
        initial_asset,
        final_asset,
        start,
        end
    )

    mdd = calculate_mdd(
        equity_df["자산"]
    )

    sharpe = calculate_sharpe(
        equity_df["자산"]
    )

    win_rate = 0.0
    avg_return = 0.0

    if len(trade_df):
        win_rate = (
            (trade_df["return_pct"] > 0)
            .mean() * 100
        )
        avg_return = trade_df["return_pct"].mean()

    return {
        "CAGR": round(cagr, 2),
        "MDD": round(mdd, 2),
        "Sharpe": round(sharpe, 2),
        "Trades": len(trade_df),
        "WinRate": round(win_rate, 2),
        "AvgReturn": round(avg_return, 2)
    }
