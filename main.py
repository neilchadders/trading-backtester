import pandas as pd

from backtesting import Backtest, Strategy
from backtesting.lib import crossover

data = pd.read_csv(
    "data/nasdaq_15m.csv",
    index_col=0
)

data.index = pd.to_datetime(data.index, utc=True)
data = data.sort_index().dropna()


def EMA(values, period):
    return pd.Series(values).ewm(
        span=period,
        adjust=False,
        min_periods=period
    ).mean()

class EMAStrategy(Strategy):

    def init(self):
        self.ema20 = self.I(EMA, self.data.Close, 20)
        self.ema200 = self.I(EMA, self.data.Close, 200)

    def next(self):
        if crossover(self.ema20, self.ema200):
            self.buy()

        elif crossover(self.ema200, self.ema20):
            self.position.close()



bt = Backtest(
    data,
    EMAStrategy,
    cash=100000,
    commission=0.001,
    exclusive_orders=True,
    finalize_trades=True
)
results = bt.run()

print(results)

print(results["_trades"])

bt.plot()