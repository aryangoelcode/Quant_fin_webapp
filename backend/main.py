from __future__ import annotations

from pathlib import Path
from typing import List, Optional

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .models import (
    RunMetrics,
    StrategyParameters,
    StrategyRunRequest,
    StrategyRunResponse,
    StrategyRunResult,
    StrategyRunSummary,
)
from .runtime import StrategyRuntimeError
from .simulation import SimulationConfig, aggregate_results, run_simulation

app = FastAPI(
    title="Quant Strategy API",
    description="REST API for running Python-based quantitative strategy experiments.",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"

if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")


@app.get("/", include_in_schema=False)
async def serve_frontend() -> FileResponse:
    index_file = FRONTEND_DIR / "index.html"
    if not index_file.exists():
        raise HTTPException(status_code=404, detail="Front-end not found")
    return FileResponse(index_file)


@app.post("/api/strategies/run", response_model=StrategyRunResponse)
async def run_strategy(request: StrategyRunRequest) -> StrategyRunResponse:
    outputs = []
    price_override: Optional[List[float]] = None
    if request.price_data is not None:
        price_override = [float(value) for value in request.price_data]

    for run_index in range(request.runs):
        parameters: StrategyParameters = request.parameters
        length = len(price_override) if price_override is not None else parameters.path_length
        base_seed = parameters.seed
        run_seed = base_seed + run_index if base_seed is not None else None

        config = SimulationConfig(
            mu=parameters.mu,
            sigma=parameters.sigma,
            length=length,
            start_price=parameters.start_price,
            initial_capital=parameters.initial_capital,
            transaction_cost=parameters.transaction_cost,
            seed=run_seed,
        )

        try:
            output = run_simulation(request.code, config, price_override=price_override)
        except StrategyRuntimeError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        outputs.append((run_index + 1, run_seed, output))

    summary_payload = aggregate_results([entry[2] for entry in outputs])

    results = [
        StrategyRunResult(
            run=index,
            seed=seed,
            metrics=RunMetrics(**output.metrics),
            equity_curve=output.equity_curve,
            price_series=output.price_series,
            weights=output.weights,
        )
        for index, seed, output in outputs
    ]

    response = StrategyRunResponse(
        runs=len(results),
        results=results,
        summary=StrategyRunSummary(**summary_payload),
    )
    return response
