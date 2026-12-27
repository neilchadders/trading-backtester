import pandas as pd

df = pd.read_csv("data/mnq_1m_2022_2026.csv")

df["ts_event"] = pd.to_datetime(
    df["ts_event"], utc=True
)

df = df.sort_values("ts_event")

print("\nFIRST FIVE ROWS")
print(df.head())

print("\nDATA SUMMARY")
print(f"Total candles: {len(df):,}")
print(f"Start: {df['ts_event'].min()}")
print(f"End: {df['ts_event'].max()}")
print(f"Contracts: {df['instrument_id'].nunique()}")
print(f"Duplicate timestamps: {df['ts_event'].duplicated().sum()}")

print("\nMISSING VALUES")
print(df.isna().sum())

print("\nCONTRACT CHANGES")
changes = df["instrument_id"].ne(
    df["instrument_id"].shift()
)

print(df.loc[changes, [
    "ts_event",
    "instrument_id",
    "close"
]].to_string(index=False))