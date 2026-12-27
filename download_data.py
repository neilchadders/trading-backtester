import yfinance as yf
from pathlib import Path

Path("data").mkdir(exist_ok=True)

data = yf.download(
    "MNQ=F",
    period="60d",
    interval="15m",
    auto_adjust=False,
    multi_level_index=False
)

if data.empty:
    raise RuntimeError("No market data downloaded")

data.to_csv("data/nasdaq_15m.csv")

print(data.head())
print(f"Downloaded {len(data)} candles")