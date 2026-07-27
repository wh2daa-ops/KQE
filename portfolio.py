"""
KQE - portfolio.py
Portfolio / execution engine
"""

from dataclasses import dataclass
from config import Config

@dataclass
class Trade:
    buy_date: object
    sell_date: object
    buy_price: float
    sell_price: float
    shares: int
    return_pct: float


class Portfolio:

    def __init__(self):
        self.cash = Config.INITIAL_CASH
        self.position = False
        self.shares = 0
        self.buy_price = None
        self.buy_date = None
        self.trades = []

    def buy(self, date, price):
        if self.position:
            return

        price *= (1 + Config.BUY_FEE + Config.SLIPPAGE)

        self.shares = int(self.cash // price)
        if self.shares <= 0:
            return

        self.cash -= self.shares * price
        self.buy_price = price
        self.buy_date = date
        self.position = True

    def sell(self, date, price):
        if not self.position:
            return

        price *= (1 - Config.SELL_FEE - Config.SLIPPAGE)

        self.cash += self.shares * price

        ret = (price - self.buy_price) / self.buy_price * 100

        self.trades.append(
            Trade(
                self.buy_date,
                date,
                round(self.buy_price,2),
                round(price,2),
                self.shares,
                round(ret,2)
            )
        )

        self.position = False
        self.shares = 0
        self.buy_price = None
        self.buy_date = None

    def equity(self, close_price):
        if self.position:
            return self.cash + self.shares * close_price
        return self.cash
