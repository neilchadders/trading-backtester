import pandas as pd

df = pd.read_csv("data/mnq_1m_2022_2026.csv")

df["ts_event"] = pd.to_datetime(
    df["ts_event"], utc=True
)

df = df.sort_values("ts_event")


def resample_data(df, timeframe):

    bars = df.groupby([
        pd.Grouper(key="ts_event", freq=timeframe),
        "instrument_id"
    ]).agg(
        Open=("open", "first"),
        High=("high", "max"),
        Low=("low", "min"),
        Close=("close", "last"),
        Volume=("volume", "sum"),
        Minutes=("close", "size")
    ).reset_index()

    bars = bars.sort_values("ts_event")

    bars.rename(columns={
        "instrument_id": "InstrumentID"
    }, inplace=True)

    bars["NewContract"] = bars["InstrumentID"].ne(
        bars["InstrumentID"].shift()
    )

    return bars


for timeframe in ["5min", "15min", "30min", "1h"]:

    bars = resample_data(df, timeframe)

    filename = f"data/mnq_{timeframe}_2022_2026.csv"

    bars.to_csv(filename, index=False)

    print(f"{timeframe}: {len(bars):,} candles saved")