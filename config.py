"""
KQE - config.py
"""

from dataclasses import dataclass

@dataclass(frozen=True)
class Config:
    START_DATE = "20100101"
    END_DATE = "20261231"

    UNIVERSE = "KOSPI200"

    INITIAL_CASH = 100_000_000

    MAX_POSITIONS = 1
    POSITION_SIZE = 1.0

    BREAKOUT_DAYS = 252
    ENTRY_NEXT_OPEN = True

    MA_EXIT = 20

    MIN_AVG_VALUE = 2_000_000_000
    VALUE_LOOKBACK = 20

    BUY_FEE = 0.00015
    SELL_FEE = 0.00015
    SLIPPAGE = 0.0005

    SAVE_EXCEL = True
    SAVE_CHART = True
    SHOW_PROGRESS = True
