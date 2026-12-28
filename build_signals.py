import pandas as pd


def load_data(filename, minutes):
    df = pd.read_csv(filename)

    df["ts_event"] = pd.to_datetime(
        df["ts_event"], utc=True
    )

    # Use only development data for now
   # df = df[df["ts_event"] < "2025-01-01"]

    # Exclude incomplete candles
    df = df[df["Minutes"] == minutes]

    return df.sort_values("ts_event").copy()


trend = load_data(
    "data/mnq_15min_2022_2026.csv", 15
)

entry = load_data(
    "data/mnq_5min_2022_2026.csv", 5
)


# Calculate EMAs separately for each contract
for period in [20, 200]:

    trend[f"EMA{period}"] = (
        trend.groupby("InstrumentID")["Close"]
        .transform(
            lambda x: x.ewm(
                span=period,
                adjust=False,
                min_periods=period
            ).mean()
        )
    )


# Indicators become available when candles close
trend["TrendTime"] = (
    trend["ts_event"] + pd.Timedelta(minutes=15)
)

entry["SignalTime"] = (
    entry["ts_event"] + pd.Timedelta(minutes=5)
)


# Identify consecutive candles
bullish = entry["Close"] > entry["Open"]
bearish = entry["Close"] < entry["Open"]

consecutive = (
    entry["ts_event"].diff().eq(pd.Timedelta(minutes=5))
    & entry["ts_event"].diff(2).eq(pd.Timedelta(minutes=10))
    & entry["InstrumentID"].eq(entry["InstrumentID"].shift())
    & entry["InstrumentID"].eq(entry["InstrumentID"].shift(2))
)

entry["ThreeBullish"] = (
    bullish.rolling(3).sum().eq(3) & consecutive
)

entry["ThreeBearish"] = (
    bearish.rolling(3).sum().eq(3) & consecutive
)


# Match entry candles to completed trend candles
df = pd.merge_asof(
    entry.sort_values("SignalTime"),
    trend[[
        "TrendTime", "InstrumentID", "EMA20", "EMA200"
    ]].sort_values("TrendTime"),
    left_on="SignalTime",
    right_on="TrendTime",
    by="InstrumentID",
    direction="backward",
    tolerance=pd.Timedelta(minutes=15)
)

# Calculate two-week directional bias
LOOKBACK_DAYS = 10

def session_date(timestamps):
    return (
        timestamps.dt.tz_convert("America/Chicago")
        .dt.tz_localize(None)
        + pd.Timedelta(hours=7)
    ).dt.normalize()


trend["SessionDate"] = session_date(trend["ts_event"])

daily = (
    trend.groupby(["InstrumentID", "SessionDate"])["Close"]
    .last()
    .reset_index()
    .sort_values(["InstrumentID", "SessionDate"])
)

grouped = daily.groupby("InstrumentID")["Close"]

daily["TrendBias"] = (
    grouped.shift(1)
    - grouped.shift(LOOKBACK_DAYS + 1)
)

df["SessionDate"] = session_date(df["SignalTime"])

df = df.merge(
    daily[["InstrumentID", "SessionDate", "TrendBias"]],
    on=["InstrumentID", "SessionDate"],
    how="left"
)

# Filter by UK trading hours
uk_time = df["SignalTime"].dt.tz_convert("Europe/London")

minutes = uk_time.dt.hour * 60 + uk_time.dt.minute

session = (
    (minutes >= 1020)
    & (minutes < 1080)
    & (uk_time.dt.day_of_week != 3)
)

df["Signal"] = "NONE"

df.loc[
    session
    & (df["TrendBias"] > 0)
    & (df["EMA20"] > df["EMA200"])
    & df["ThreeBullish"],
    "Signal"
] = "LONG"

df.loc[
    session
    & (df["TrendBias"] < 0)
    & (df["EMA20"] < df["EMA200"])
    & df["ThreeBearish"],
    "Signal"
] = "SHORT"


signals = df[df["Signal"] != "NONE"]

signals.to_csv("data/signals.csv", index=False)

print(signals["Signal"].value_counts())
print(f"Total signals: {len(signals):,}")