# Quant Strategy Sandbox

Interactive FastAPI application for experimenting with quantitative trading ideas. Supply Python code that exposes a `strategy(prices, context)` entry point, run Monte Carlo simulations server-side, and inspect aggregated metrics from the web UI.

## Project Layout

- `backend/` – FastAPI service plus simulation engine that executes strategy code in a restricted namespace.
- `frontend/` – Lightweight single-page UI (vanilla JS) that calls the API and visualises run statistics.
- `requirements.txt` – Runtime dependencies (`fastapi`, `uvicorn`, `numpy`, `pydantic`).

## Quick Start

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn backend.main:app --reload
```

Open `http://127.0.0.1:8000/` in your browser, paste or edit the default strategy, tweak the simulation settings, and press **Run Backtest**. Results and summary metrics appear instantly.

## Strategy Contract

Your code must define a top-level function named `strategy(prices, context)`:

```python
def strategy(prices, context):
    # prices: list of floats (one price per day)
    # context: dict with mu, sigma, initial_capital, transaction_cost, seed, np
    weights = []
    for idx in range(len(prices) - 1):
        weights.append(0.5)  # long 50%
    return weights
```

Return a list/array of daily portfolio weights (one value per trading day except the last). The engine aligns and pads/truncates as needed, applies optional transaction costs on turnover, and reports:

- Final and average capital
- Total / annualised return
- Annualised volatility and Sharpe ratio
- Maximum drawdown
- Hit rate (fraction of positive daily returns)
- Average leverage (mean absolute weight)

## REST API

`POST /api/strategies/run`

```json
{
  "code": "def strategy(prices, context): ...",
  "runs": 25,
  "parameters": {
    "path_length": 252,
    "mu": 0.12,
    "sigma": 0.25,
    "initial_capital": 100000,
    "start_price": 100,
    "transaction_cost": 0.0005,
    "seed": 123
  },
  "price_data": [100, 100.8, 101.5]
}
```

- `price_data` is optional; when omitted the service synthesises a GBM path for each run.
- `runs` controls Monte Carlo repetitions (max 200). Seeds increment automatically when provided.

The response returns per-run metrics, the simulated price series, equity curve, and aggregated statistics for quick comparison.

Example CLI usage:

```bash
curl -X POST http://127.0.0.1:8000/api/strategies/run \
  -H "Content-Type: application/json" \
  -d @payload.json
```

## Notes & Safety

- Strategy code executes locally with a trimmed set of builtins (`math`, `numpy`, simple iterators). External imports and file/network access are intentionally unavailable.
- Monte Carlo price generation uses numpy's default RNG; supply `price_data` to run against external datasets.
- Extend the backend easily to plug in live data feeds, persist strategy definitions, or queue longer simulations.
