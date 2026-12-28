import pandas as pd

df = pd.read_csv("data/trades.csv")

df["EntryTime"] = pd.to_datetime(
    df["EntryTime"], utc=True
)

uk_time = df["EntryTime"].dt.tz_convert("Europe/London")

df["Hour"] = uk_time.dt.hour
df["Year"] = uk_time.dt.year
df["Weekday"] = uk_time.dt.day_name()


def analyse(column):

    summary = df.groupby(column).agg(
        Trades=("PnL", "count"),
        NetProfit=("PnL", "sum"),
        AveragePnL=("PnL", "mean"),
        WinRate=("PnL", lambda x: (x > 0).mean() * 100)
    )

    print(f"\nRESULTS BY {column.upper()}")
    print(summary.round(2))


analyse("Side")
analyse("Year")
analyse("Hour")
analyse("Weekday")
analyse("Reason")

print("\nAverage winner:",
      df.loc[df["PnL"] > 0, "PnL"].mean())

print("Average loser:",
      df.loc[df["PnL"] < 0, "PnL"].mean())

print("Total assumed commission:",
      df["Contracts"].sum() * 1.50)