"""
KQE - data.py
Data access layer
"""

from pykrx import stock
import pandas as pd
from config import Config


def get_universe():
    """
    Return ticker list according to Config.UNIVERSE.
    """
    if Config.UNIVERSE == "KOSPI200":
        return stock.get_index_portfolio_deposit_file("1028")

    elif Config.UNIVERSE == "KOSPI":
        return stock.get_market_ticker_list(market="KOSPI")

    elif Config.UNIVERSE == "KOSDAQ":
        return stock.get_market_ticker_list(market="KOSDAQ")

    elif Config.UNIVERSE == "ALL":
        return (
            stock.get_market_ticker_list(market="KOSPI")
            + stock.get_market_ticker_list(market="KOSDAQ")
        )

    raise ValueError(f"Unknown universe: {Config.UNIVERSE}")


def load_price(ticker: str) -> pd.DataFrame:
    """
    Load OHLCV data and calculate indicators used by the strategy.
    """
    df = stock.get_market_ohlcv_by_date(
        Config.START_DATE,
        Config.END_DATE,
        ticker,
    ).copy()

    if df.empty:
        return df

    df["VALUE"] = df["종가"] * df["거래량"]
    df["AVG_VALUE20"] = df["VALUE"].rolling(Config.VALUE_LOOKBACK).mean()

    df["MA20"] = df["종가"].rolling(Config.MA_EXIT).mean()

    df["HH"] = (
        df["종가"]
        .rolling(Config.BREAKOUT_DAYS)
        .max()
        .shift(1)
    )

    df["NEXT_OPEN"] = df["시가"].shift(-1)

    return df
