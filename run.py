"""
KQE v0.6 (Starter)
- KOSPI200 scan
- 52-week breakout
- Next-open execution
- MA20 exit
"""
from pykrx import stock
import pandas as pd

START="20180101"
END="20261231"

def backtest_ticker(ticker):
    df=stock.get_market_ohlcv_by_date(START,END,ticker)
    if len(df)<260:
        return None
    df["MA20"]=df["종가"].rolling(20).mean()
    df["HH252"]=df["종가"].rolling(252).max().shift(1)
    df["NextOpen"]=df["시가"].shift(-1)
    cash=100_000_000
    shares=0
    pos=False
    buy=0
    trades=[]
    for i in range(len(df)-1):
        r=df.iloc[i]
        if pd.isna(r["HH252"]) or pd.isna(r["MA20"]) or pd.isna(r["NextOpen"]):
            continue
        if not pos:
            if r["종가"]>r["HH252"]:
                buy=r["NextOpen"]
                shares=int(cash//buy)
                cash-=shares*buy
                pos=True
        else:
            if r["종가"]<r["MA20"]:
                sell=r["NextOpen"]
                cash+=shares*sell
                trades.append((sell-buy)/buy*100)
                shares=0
                pos=False
    if pos:
        cash+=shares*df.iloc[-1]["종가"]
    years=(df.index[-1]-df.index[0]).days/365.25
    cagr=(cash/100_000_000)**(1/years)-1
    return {
        "ticker":ticker,
        "trades":len(trades),
        "win_rate": round(sum(x>0 for x in trades)/len(trades)*100,2) if trades else 0,
        "avg_return": round(sum(trades)/len(trades),2) if trades else 0,
        "final_asset": int(cash),
        "cagr": round(cagr*100,2)
    }

tickers=stock.get_index_portfolio_deposit_file("1028")  # KOSPI200
results=[]
for t in tickers:
    try:
        r=backtest_ticker(t)
        if r:
            results.append(r)
            print(r)
    except Exception as e:
        print(t,e)

df=pd.DataFrame(results).sort_values("cagr",ascending=False)
print(df.head(20))
df.to_excel("kqe_kospi200_result.xlsx",index=False)
print("Saved: kqe_kospi200_result.xlsx")
