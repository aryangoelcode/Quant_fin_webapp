from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, List, Optional

import numpy as np

from .runtime import StrategyRuntimeError, evaluate_strategy

TradingContext = Dict[str, object]


@dataclass
class SimulationConfig:
    mu: float
    sigma: float
    length: int
    start_price: float
    initial_capital: float
    transaction_cost: float
    seed: Optional[int]


@dataclass
class SimulationOutput:
    weights: List[float]
    equity_curve: List[float]
    metrics: Dict[str, float]
    price_series: List[float]
    seed: Optional[int]


def _generate_price_series(config: SimulationConfig, rng: np.random.Generator) -> List[float]:
    dt = 1.0 / 252.0
    prices = [float(config.start_price)]
    for _ in range(config.length - 1):
        shock = rng.normal()
        step = (config.mu - 0.5 * config.sigma ** 2) * dt + config.sigma * math.sqrt(dt) * shock
        prices.append(float(prices[-1] * math.exp(step)))
    return prices


def _align_weights(weights: List[float], periods: int) -> List[float]:
    if len(weights) == periods:
        return [float(w) for w in weights]
    if len(weights) < periods:
        if not weights:
            raise StrategyRuntimeError("Strategy returned no weights")
        padded = list(weights) + [float(weights[-1])] * (periods - len(weights))
        return padded
    return [float(w) for w in weights[:periods]]


def _compute_metrics(
    prices: List[float],
    weights: List[float],
    initial_capital: float,
    transaction_cost: float,
) -> Dict[str, float | List[float]]:
    periods = len(prices) - 1
    aligned_weights = _align_weights(weights, periods)

    capital = float(initial_capital)
    equity_curve = [capital]
    daily_returns: List[float] = []
    prev_weight = 0.0

    for idx in range(periods):
        price_today = prices[idx]
        price_tomorrow = prices[idx + 1]
        price_return = (price_tomorrow - price_today) / price_today
        target_weight = float(aligned_weights[idx])
        turnover = abs(target_weight - prev_weight)
        net_return = target_weight * price_return - turnover * transaction_cost

        capital *= 1.0 + net_return
        equity_curve.append(float(capital))
        daily_returns.append(net_return)
        prev_weight = target_weight

    equity_curve = [float(value) for value in equity_curve]

    if daily_returns:
        returns_arr = np.array(daily_returns, dtype=float)
        mean_daily = float(np.mean(returns_arr))
        std_daily = float(np.std(returns_arr, ddof=0))
        hit_rate = float(np.mean(returns_arr > 0))
        annualized_return = (1.0 + mean_daily) ** 252 - 1.0
        annualized_vol = std_daily * math.sqrt(252)
        sharpe = (mean_daily / std_daily) * math.sqrt(252) if std_daily > 0 else 0.0
    else:
        mean_daily = 0.0
        std_daily = 0.0
        hit_rate = 0.0
        annualized_return = 0.0
        annualized_vol = 0.0
        sharpe = 0.0

    total_return = capital / initial_capital - 1.0

    running_peak = equity_curve[0]
    max_drawdown = 0.0
    for value in equity_curve:
        running_peak = max(running_peak, value)
        drawdown = 1.0 - value / running_peak if running_peak > 0 else 0.0
        max_drawdown = max(max_drawdown, drawdown)

    average_leverage = float(np.mean(np.abs(aligned_weights))) if aligned_weights else 0.0

    return {
        "equity_curve": equity_curve,
        "weights": [float(w) for w in aligned_weights],
        "final_capital": float(capital),
        "total_return": float(total_return),
        "annualized_return": float(annualized_return),
        "annualized_volatility": float(annualized_vol),
        "sharpe_ratio": float(sharpe),
        "max_drawdown": float(max_drawdown),
        "hit_rate": float(hit_rate),
        "average_leverage": float(average_leverage),
    }


def run_simulation(
    code: str,
    config: SimulationConfig,
    price_override: Optional[List[float]] = None,
) -> SimulationOutput:
    rng = np.random.default_rng(config.seed)
    prices = price_override if price_override is not None else _generate_price_series(config, rng)

    context: TradingContext = {
        "mu": config.mu,
        "sigma": config.sigma,
        "initial_capital": config.initial_capital,
        "transaction_cost": config.transaction_cost,
        "seed": config.seed,
        "np": np,
    }

    weights = evaluate_strategy(code, prices, context)
    metrics = _compute_metrics(prices, weights, config.initial_capital, config.transaction_cost)

    return SimulationOutput(
        weights=metrics.pop("weights"),
        equity_curve=metrics.pop("equity_curve"),
        metrics=metrics,
        price_series=[float(p) for p in prices],
        seed=config.seed,
    )


def aggregate_results(outputs: List[SimulationOutput]) -> Dict[str, float]:
    if not outputs:
        raise ValueError("No simulation outputs to aggregate")

    final_capitals = np.array([run.metrics["final_capital"] for run in outputs], dtype=float)
    total_returns = np.array([run.metrics["total_return"] for run in outputs], dtype=float)
    sharpe_values = np.array([run.metrics["sharpe_ratio"] for run in outputs], dtype=float)

    return {
        "average_final_capital": float(np.mean(final_capitals)),
        "std_final_capital": float(np.std(final_capitals, ddof=0)),
        "best_final_capital": float(np.max(final_capitals)),
        "worst_final_capital": float(np.min(final_capitals)),
        "average_total_return": float(np.mean(total_returns)),
        "average_sharpe": float(np.mean(sharpe_values)),
    }
