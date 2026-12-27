import os
import requests
from pathlib import Path

api_key = os.environ["DATABENTO_API_KEY"]

url = "https://hist.databento.com/v0/timeseries.get_range"

params = {
    "dataset": "GLBX.MDP3",
    "symbols": "MNQ.v.0",
    "stype_in": "continuous",
    "schema": "ohlcv-1m",
    "start": "2022-01-01",
    "end": "2026-12-25",
    "encoding": "csv",
    "compression": "none",
    "pretty_px": "true",
    "pretty_ts": "true",
    "map_symbols": "true"
}

Path("data").mkdir(exist_ok=True)

file = Path("data/mnq_1m_2022_2026.csv")
temp = file.with_suffix(".part")

if file.exists() or temp.exists():
    raise SystemExit("Data file already exists. Check it before downloading again.")

confirm = input("Download data for estimated $6.44? (y/n): ")

if confirm.lower() != "y":
    raise SystemExit("Download cancelled.")

print("Downloading historical data...")

with requests.post(
    url,
    data=params,
    auth=(api_key, ""),
    stream=True,
    timeout=(15, 120)
) as response:

    response.raise_for_status()

    with temp.open("wb") as f:
        for chunk in response.iter_content(chunk_size=65536):
            f.write(chunk)

temp.rename(file)

print(f"Download complete: {file}")
print(f"File size: {file.stat().st_size / 1024**2:.2f} MB")