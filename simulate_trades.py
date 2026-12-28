import math
import pandas as pd

STARTING_BALANCE = 400000
RISK = 8000
RR = 2
ATR_MULTIPLIER = 1.5
POINT_VALUE = 2
TICK = 0.25
FEE = 0.75
MAX_TRADES = 2
MAX_CONTRACTS = 200

# FTMO 2-Step loss limits
MAX_DAILY_LOSS = STARTING_BALANCE * 0.05
MAX_TOTAL_LOSS = STARTING_BALANCE * 0.10


# Load signals
signals = pd.read_csv("data/signals.csv")

signals["SignalTime"] = pd.to_datetime(
    signals["SignalTime"], utc=True
)


# Calculate ATR from completed 5-minute candles
five = pd.read_csv("data/mnq_5min_2022_2026.csv")

five["ts_event"] = pd.to_datetime(
    five["ts_event"], utc=True
)

five = five[five["Minutes"] == 5]
five = five.sort_values("ts_event").copy()

previous_close = five.groupby(
    "InstrumentID"
)["Close"].shift()

five["TR"] = pd.concat([
    five["High"] - five["Low"],
    (five["High"] - previous_close).abs(),
    (five["Low"] - previous_close).abs()
], axis=1).max(axis=1)

five["ATR"] = five.groupby(
    "InstrumentID"
)["TR"].transform(
    lambda x: x.rolling(14).mean()
)

five["SignalTime"] = (
    five["ts_event"] + pd.Timedelta(minutes=5)
)

signals = signals.merge(
    five[["SignalTime", "InstrumentID", "ATR"]],
    on=["SignalTime", "InstrumentID"],
    how="left"
).dropna(subset=["ATR"])


# Load one-minute execution data
minute = pd.read_csv("data/mnq_1m_2022_2026.csv")

minute["ts_event"] = pd.to_datetime(
    minute["ts_event"], utc=True
)

minute = minute.set_index("ts_event").sort_index()


# Initialise simulation
trades = []
daily_counts = {}

busy_until = pd.Timestamp(
    "2022-01-01", tz="UTC"
)

risk_skipped = 0

balance = float(STARTING_BALANCE)
day_open_balances = {}
equity_log = []


# Record account equity
def record_equity(ts, equity):

    prop_day = ts.tz_convert(
        "Europe/Prague"
    ).date()

    day_start = day_open_balances[prop_day]

    equity_log.append({
        "Time": ts,
        "Equity": equity,
        "DayStart": day_start,
        "DailyFloor": day_start - MAX_DAILY_LOSS,
        "OverallFloor": (
            STARTING_BALANCE - MAX_TOTAL_LOSS
        )
    })


# Simulate trades
for s in signals.sort_values("SignalTime").itertuples():

    t = s.SignalTime

    day = t.tz_convert(
        "Europe/London"
    ).date()

    if t < busy_until:
        continue

    if daily_counts.get(day, 0) >= MAX_TRADES:
        continue

    if t not in minute.index:
        continue

    if minute.loc[t, "instrument_id"] != s.InstrumentID:
        continue

    side = 1 if s.Signal == "LONG" else -1

    distance = math.ceil(
        s.ATR * ATR_MULTIPLIER / TICK
    ) * TICK

    if distance <= 0:
        continue

    risk_per_contract = (
        (distance + TICK) * POINT_VALUE
        + 2 * FEE
    )

    contracts = min(
        int(RISK / risk_per_contract),
        MAX_CONTRACTS
    )

    if contracts < 1:
        risk_skipped += 1
        continue

    entry = minute.loc[t, "open"] + side * TICK

    stop = entry - side * distance

    target = entry + side * distance * RR

    end = pd.Timestamp(
        f"{day} 18:30",
        tz="Europe/London"
    ).tz_convert("UTC")

    window = minute.loc[t:end]

    if not window["instrument_id"].eq(
        s.InstrumentID
    ).all():
        raise RuntimeError(
            "Unexpected contract change"
        )

    # FTMO day uses Central European time
    prop_day = t.tz_convert(
        "Europe/Prague"
    ).date()

    day_open_balances.setdefault(
        prop_day, balance
    )

    # Calculate equity including unrealised PnL
    def mark_equity(ts, price):

        unrealised_pnl = (
            side * (price - entry)
            * contracts * POINT_VALUE
            - contracts * 2 * FEE
        )

        record_equity(
            ts,
            balance + unrealised_pnl
        )

    # Monitor each one-minute candle
    for ts, bar in window.iterrows():

        adverse = (
            bar["low"]
            if side == 1
            else bar["high"]
        )

        favourable = (
            bar["high"]
            if side == 1
            else bar["low"]
        )

        exit_time = ts + pd.Timedelta(minutes=1)

        # Close at session end
        if ts >= end:

            exit_price = bar["open"] - side * TICK
            reason = "SESSION"
            break

        # Stop-loss gap
        if side * (bar["open"] - stop) <= 0:

            exit_price = bar["open"] - side * TICK
            reason = "STOP"
            break

        # Target reached at candle open
        if side * (bar["open"] - target) >= 0:

            exit_price = target
            reason = "TARGET"
            break

        # Record equity at candle open
        mark_equity(
            ts,
            bar["open"] - side * TICK
        )

        # Stop first if both levels are hit
        if side * (adverse - stop) <= 0:

            exit_price = stop - side * TICK
            reason = "STOP"
            break

        # Record adverse unrealised equity
        mark_equity(
            ts,
            adverse - side * TICK
        )

        # Take profit
        if side * (favourable - target) >= 0:

            exit_price = target
            reason = "TARGET"
            break

        # Record favourable unrealised equity
        mark_equity(
            ts,
            favourable - side * TICK
        )

        # Record equity at candle close
        mark_equity(
            ts,
            bar["close"] - side * TICK
        )

    else:

        exit_price = (
            window.iloc[-1]["close"]
            - side * TICK
        )

        reason = "DATA_END"

    # Calculate realised profit or loss
    pnl = (
        side * (exit_price - entry)
        * contracts * POINT_VALUE
        - contracts * 2 * FEE
    )

    # Update account balance and equity
    balance += pnl

    record_equity(exit_time, balance)

    trades.append({
        "EntryTime": t,
        "ExitTime": exit_time,
        "Side": s.Signal,
        "Contracts": contracts,
        "Entry": entry,
        "Exit": exit_price,
        "Reason": reason,
        "PnL": pnl
    })

    busy_until = exit_time

    daily_counts[day] = (
        daily_counts.get(day, 0) + 1
    )


# Calculate results
results = pd.DataFrame(trades)

if results.empty:
    raise SystemExit("No qualifying trades")

results.to_csv(
    "data/trades.csv",
    index=False
)

profits = results.loc[
    results["PnL"] > 0, "PnL"
].sum()

losses = -results.loc[
    results["PnL"] < 0, "PnL"
].sum()

equity = STARTING_BALANCE + pd.Series(
    [0] + results["PnL"].tolist()
).cumsum()

drawdown = equity - equity.cummax()


# Standard backtest results
print("\nBACKTEST RESULTS")

print(f"Risk per trade: ${RISK:,.2f}")

print(f"Trades: {len(results)}")

print(f"Skipped on risk: {risk_skipped}")

print(
    f"Net profit: "
    f"${results['PnL'].sum():,.2f}"
)

print(
    f"Win rate: "
    f"{(results['PnL'] > 0).mean():.2%}"
)

print(
    f"Final balance: "
    f"${equity.iloc[-1]:,.2f}"
)

print(
    f"Total return: "
    f"{results['PnL'].sum() / STARTING_BALANCE:.2%}"
)

print(
    f"Closed-trade drawdown: "
    f"${drawdown.min():,.2f}"
)

if losses > 0:
    print(f"Profit factor: {profits / losses:.2f}")

print("\nExit reasons:")

print(results["Reason"].value_counts())


# FTMO-style risk assessment
marks = pd.DataFrame(equity_log)

marks["DailyBreach"] = (
    marks["Equity"] < marks["DailyFloor"]
)

marks["OverallBreach"] = (
    marks["Equity"] < marks["OverallFloor"]
)

marks["DailyLoss"] = (
    marks["DayStart"] - marks["Equity"]
)

peak = marks["Equity"].cummax().clip(
    lower=STARTING_BALANCE
)

marks["Drawdown"] = peak - marks["Equity"]

breaches = marks[
    marks["DailyBreach"]
    | marks["OverallBreach"]
]

worst_daily_loss = max(
    0, marks["DailyLoss"].max()
)

lowest_equity = marks["Equity"].min()

intraday_drawdown = marks["Drawdown"].max()


print("\nFTMO RISK ASSESSMENT")
print("-" * 40)

print(
    f"Daily loss limit: "
    f"${MAX_DAILY_LOSS:,.2f}"
)

print(
    f"Overall loss limit: "
    f"${MAX_TOTAL_LOSS:,.2f}"
)

print(
    f"Lowest account equity: "
    f"${lowest_equity:,.2f}"
)

print(
    f"Worst daily loss: "
    f"${worst_daily_loss:,.2f}"
)

print(
    f"Worst daily loss percentage: "
    f"{worst_daily_loss / STARTING_BALANCE:.2%}"
)

print(
    f"Estimated intraday drawdown: "
    f"${intraday_drawdown:,.2f}"
)

print(
    f"Daily loss headroom: "
    f"${MAX_DAILY_LOSS - worst_daily_loss:,.2f}"
)

print(
    f"Overall loss headroom: "
    f"${lowest_equity - (STARTING_BALANCE - MAX_TOTAL_LOSS):,.2f}"
)

if breaches.empty:

    print("\nNO MODELLED LOSS-LIMIT BREACHES")

else:

    first = breaches.iloc[0]

    print("\nLOSS LIMIT BREACHED")

    print(f"First breach: {first['Time']}")

    print(f"Equity: ${first['Equity']:,.2f}")

    print(f"Daily breach: {first['DailyBreach']}")

    print(f"Overall breach: {first['OverallBreach']}")

    print(
        "Warning: Results after the first breach "
        "are hypothetical."
    )

# Export detailed equity history
marks.to_csv(
    "data/equity_curve.csv",
    index=False
)