import os
import requests

api_key = os.environ["DATABENTO_API_KEY"]

url = "https://hist.databento.com/v0/metadata.get_cost"

params = {
    "dataset": "GLBX.MDP3",
    "symbols": "MNQ.v.0",
    "stype_in": "continuous",
    "schema": "ohlcv-1m",
    "start": "2022-01-01",
    "end": "2026-12-25"
}

response = requests.get(
    url,
    params=params,
    auth=(api_key, ""),
    timeout=60
)

response.raise_for_status()

cost = float(response.json())

print(f"Estimated cost: ${cost:.2f}")