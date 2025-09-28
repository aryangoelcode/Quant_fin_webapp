from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, Field, model_validator


class StrategyParameters(BaseModel):
    path_length: int = Field(252, ge=10, le=2000, description="Number of price points in each generated path")
    mu: float = Field(0.1, description="Drift term used when generating synthetic price paths")
    sigma: float = Field(0.2, gt=0, description="Volatility term used when generating synthetic price paths")
    initial_capital: float = Field(100_000.0, gt=0, description="Starting capital for the backtest")
    start_price: float = Field(100.0, gt=0, description="Initial asset price")
    transaction_cost: float = Field(0.0, ge=0, description="Linear transaction cost applied to day-to-day weight changes")
    seed: Optional[int] = Field(None, description="Base random seed for Monte Carlo runs")


class StrategyRunRequest(BaseModel):
    code: str = Field(..., min_length=1, description="Python code defining a `strategy(prices, context)` function")
    runs: int = Field(1, ge=1, le=200, description="Number of Monte Carlo runs to execute")
    parameters: StrategyParameters = StrategyParameters()
    price_data: Optional[List[float]] = Field(
        default=None,
        description="Optional explicit price series to use instead of synthetic generation"
    )

    @model_validator(mode="after")
    def validate_price_data(self) -> "StrategyRunRequest":
        if self.price_data is not None and len(self.price_data) < 2:
            raise ValueError("price_data must contain at least two prices if provided")
        return self


class RunMetrics(BaseModel):
    final_capital: float
    total_return: float
    annualized_return: float
    annualized_volatility: float
    sharpe_ratio: float
    max_drawdown: float
    hit_rate: float
    average_leverage: float


class StrategyRunResult(BaseModel):
    run: int
    seed: Optional[int]
    metrics: RunMetrics
    equity_curve: List[float]
    price_series: List[float]
    weights: List[float]


class StrategyRunSummary(BaseModel):
    average_final_capital: float
    std_final_capital: float
    best_final_capital: float
    worst_final_capital: float
    average_total_return: float
    average_sharpe: float


class StrategyRunResponse(BaseModel):
    runs: int
    results: List[StrategyRunResult]
    summary: StrategyRunSummary
