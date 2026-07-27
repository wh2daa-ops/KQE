"""
KQE - strategy.py
Breakout strategy rules
"""

import pandas as pd
from config import Config


def entry_signal(row: pd.Series) -> bool:
    """
    Entry:
    1. Close breaks above previous 252-day high
    2. 20-day average traded value filter
    """
    if pd.isna(row["HH"]) or pd.isna(row["AVG_VALUE20"]):
        return False

    return (
        row["종가"] > row["HH"]
        and row["AVG_VALUE20"] >= Config.MIN_AVG_VALUE
    )


def exit_signal(row: pd.Series) -> bool:
    """
    Exit:
    Close below MA20
    """
    if pd.isna(row["MA20"]):
        return False

    return row["종가"] < row["MA20"]
