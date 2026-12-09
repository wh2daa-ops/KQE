"""
KQE Reels - data_source.py
오늘의 52주 신고가 돌파 종목을 찾는다 (KQE 진입 조건과 동일: 종가 > 직전 252일 최고 종가).

1순위: pykrx (KRX)
2순위: yfinance (pykrx 실패 시, 대형주 고정 목록으로 축소 스캔)
--demo: 네트워크 없이 합성 데이터
"""

from __future__ import annotations

import datetime as dt
import time
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

BREAKOUT_DAYS = 252
MIN_AVG_VALUE = 2_000_000_000  # 20일 평균 거래대금 20억 (config.py와 동일)
NEAR_HIGH_PCT = 3.0            # 돌파 종목이 없을 때: 52주 고가 대비 -3% 이내

# pykrx 실패 시 사용할 KOSPI 대형주 목록 (yfinance 백업용)
FALLBACK_UNIVERSE = {
    "005930": "삼성전자", "000660": "SK하이닉스", "373220": "LG에너지솔루션",
    "207940": "삼성바이오로직스", "005380": "현대차", "000270": "기아",
    "068270": "셀트리온", "005490": "POSCO홀딩스", "035420": "NAVER",
    "105560": "KB금융", "055550": "신한지주", "012330": "현대모비스",
    "028260": "삼성물산", "006400": "삼성SDI", "051910": "LG화학",
    "035720": "카카오", "003670": "포스코퓨처엠", "086790": "하나금융지주",
    "032830": "삼성생명", "066570": "LG전자", "015760": "한국전력",
    "034730": "SK", "017670": "SK텔레콤", "030200": "KT",
    "012450": "한화에어로스페이스", "329180": "HD현대중공업", "009540": "HD한국조선해양",
    "042660": "한화오션", "010130": "고려아연", "033780": "KT&G",
    "316140": "우리금융지주", "018260": "삼성에스디에스", "011200": "HMM",
    "096770": "SK이노베이션", "003550": "LG", "010950": "S-Oil",
    "034020": "두산에너빌리티", "009150": "삼성전기", "024110": "기업은행",
    "259960": "크래프톤",
}


@dataclass
class Pick:
    ticker: str
    name: str
    close: float
    change_pct: float          # 전일 대비 등락률
    prev_high: float           # 직전 252일 최고 종가
    gap_pct: float             # (종가 / 직전 최고 - 1) * 100
    avg_value20: float         # 20일 평균 거래대금 (원)
    history: list[float] = field(default_factory=list)  # 최근 252일 종가


@dataclass
class Report:
    date: dt.date
    mode: str                  # "breakout" | "near_high"
    universe_name: str
    scanned: int
    picks: list[Pick]


# ---------------------------------------------------------------- helpers

def _evaluate(ticker: str, name: str, df: pd.DataFrame) -> Pick | None:
    """df: index=날짜, columns=[close, volume] (오름차순)."""
    if len(df) < BREAKOUT_DAYS + 2:
        return None
    close = df["close"].astype(float)
    value = close * df["volume"].astype(float)
    avg_value20 = value.rolling(20).mean().iloc[-1]
    prev_high = close.iloc[-(BREAKOUT_DAYS + 1):-1].max()
    last, prev = close.iloc[-1], close.iloc[-2]
    if not np.isfinite(avg_value20) or prev_high <= 0 or prev <= 0:
        return None
    return Pick(
        ticker=ticker,
        name=name,
        close=float(last),
        change_pct=float((last / prev - 1) * 100),
        prev_high=float(prev_high),
        gap_pct=float((last / prev_high - 1) * 100),
        avg_value20=float(avg_value20),
        history=[float(x) for x in close.iloc[-BREAKOUT_DAYS:]],
    )


def _select(cands: list[Pick], date: dt.date, universe: str, scanned: int) -> Report:
    liquid = [c for c in cands if c.avg_value20 >= MIN_AVG_VALUE]
    breakouts = sorted([c for c in liquid if c.gap_pct > 0],
                       key=lambda c: c.change_pct, reverse=True)
    if breakouts:
        return Report(date, "breakout", universe, scanned, breakouts)
    near = sorted([c for c in liquid if -NEAR_HIGH_PCT <= c.gap_pct <= 0],
                  key=lambda c: c.gap_pct, reverse=True)
    return Report(date, "near_high", universe, scanned, near)


# ---------------------------------------------------------------- sources

def scan_pykrx(sleep: float = 0.05) -> Report:
    from pykrx import stock

    end = stock.get_nearest_business_day_in_a_week()
    start = (dt.datetime.strptime(end, "%Y%m%d") - dt.timedelta(days=420)).strftime("%Y%m%d")
    tickers = stock.get_index_portfolio_deposit_file("1028")  # KOSPI200
    if not tickers:
        raise RuntimeError("KOSPI200 구성종목을 가져오지 못함")

    cands: list[Pick] = []
    last_date = None
    for t in tickers:
        try:
            raw = stock.get_market_ohlcv_by_date(start, end, t)
            if raw.empty:
                continue
            df = raw.rename(columns={"종가": "close", "거래량": "volume"})[["close", "volume"]]
            df = df[df["close"] > 0]
            last_date = max(last_date or df.index[-1], df.index[-1])
            p = _evaluate(t, stock.get_market_ticker_name(t), df)
            if p:
                cands.append(p)
        except Exception as e:  # 개별 종목 실패는 건너뜀
            print(f"[pykrx] {t} skip: {e}")
        time.sleep(sleep)

    date = (last_date or pd.Timestamp(end)).date()
    return _select(cands, date, "KOSPI200", len(tickers))


def scan_yfinance() -> Report:
    import yfinance as yf

    syms = [f"{t}.KS" for t in FALLBACK_UNIVERSE]
    raw = yf.download(syms, period="2y", interval="1d", progress=False,
                      auto_adjust=False, group_by="ticker", threads=True)
    cands: list[Pick] = []
    last_date = None
    for t, name in FALLBACK_UNIVERSE.items():
        try:
            sub = raw[f"{t}.KS"][["Close", "Volume"]].dropna()
            sub = sub.rename(columns={"Close": "close", "Volume": "volume"})
            if sub.empty:
                continue
            last_date = max(last_date or sub.index[-1], sub.index[-1])
            p = _evaluate(t, name, sub)
            if p:
                cands.append(p)
        except Exception as e:
            print(f"[yfinance] {t} skip: {e}")
    if last_date is None:
        raise RuntimeError("yfinance 데이터 없음")
    return _select(cands, last_date.date(), "KOSPI 대형주", len(FALLBACK_UNIVERSE))


def demo_report(seed: int = 7) -> Report:
    rng = np.random.default_rng(seed)
    names = [("012450", "한화에어로스페이스"), ("000660", "SK하이닉스"),
             ("329180", "HD현대중공업"), ("010130", "고려아연"), ("034020", "두산에너빌리티")]
    picks = []
    for i, (t, n) in enumerate(names):
        drift = 0.0012 + 0.0004 * (4 - i)
        steps = rng.normal(drift, 0.018, BREAKOUT_DAYS)
        prices = 50_000 * (1 + i) * np.exp(np.cumsum(steps))
        prev_high = prices[:-1].max()
        last = prev_high * (1.004 + 0.006 * (4 - i))
        prices[-2] = last / (1.025 + 0.012 * (4 - i))
        prices[-1] = last
        prices = np.round(prices, -2)
        prev_high = prices[:-1].max()
        picks.append(Pick(t, n, float(prices[-1]),
                          float((prices[-1] / prices[-2] - 1) * 100),
                          float(prev_high), float((prices[-1] / prev_high - 1) * 100),
                          float(rng.uniform(5e10, 9e11)), [float(x) for x in prices]))
    picks.sort(key=lambda c: c.change_pct, reverse=True)
    return Report(dt.date.today(), "breakout", "KOSPI200", 200, picks)


def get_report(demo: bool = False) -> Report:
    if demo:
        return demo_report()
    try:
        return scan_pykrx()
    except Exception as e:
        print(f"[data] pykrx 실패 → yfinance 백업 사용: {e}")
        return scan_yfinance()
