from __future__ import annotations

import math
from typing import Callable, Dict, List

import numpy as np


class StrategyRuntimeError(Exception):
    """Raised when strategy code cannot be executed or returns invalid output."""


_ALLOWED_BUILTINS = {
    "abs": abs,
    "min": min,
    "max": max,
    "sum": sum,
    "len": len,
    "range": range,
    "enumerate": enumerate,
    "zip": zip,
    "round": round,
    "sorted": sorted,
    "map": map,
    "filter": filter,
    "list": list,
    "dict": dict,
    "set": set,
    "tuple": tuple,
    "float": float,
    "int": int,
    "pow": pow,
}

_SAFE_GLOBALS: Dict[str, object] = {
    "__builtins__": _ALLOWED_BUILTINS,
    "math": math,
    "np": np,
}


def _load_strategy_callable(code: str) -> Callable[[List[float], Dict[str, object]], List[float]]:
    local_ns: Dict[str, object] = {}
    try:
        exec(code, _SAFE_GLOBALS.copy(), local_ns)  # nosec: executed in controlled environment
    except Exception as exc:  # pragma: no cover - surfaced through API
        raise StrategyRuntimeError(f"Failed to execute strategy code: {exc}") from exc

    strategy = local_ns.get("strategy")
    if strategy is None or not callable(strategy):
        raise StrategyRuntimeError("Strategy code must define a callable named 'strategy(prices, context)'.")

    return strategy  # type: ignore[return-value]


def evaluate_strategy(code: str, prices: List[float], context: Dict[str, object]) -> List[float]:
    strategy = _load_strategy_callable(code)

    try:
        raw_result = strategy(prices, context)
    except Exception as exc:  # pragma: no cover - surfaced through API
        raise StrategyRuntimeError(f"Strategy execution failed: {exc}") from exc

    if raw_result is None:
        raise StrategyRuntimeError("Strategy must return a sequence of portfolio weights.")

    if isinstance(raw_result, np.ndarray):
        weights = raw_result.astype(float).tolist()
    else:
        try:
            weights = [float(value) for value in raw_result]
        except TypeError as exc:
            raise StrategyRuntimeError("Strategy output must be an iterable of numeric weights.") from exc
        except ValueError as exc:
            raise StrategyRuntimeError("Strategy output contains non-numeric values.") from exc

    if not weights:
        raise StrategyRuntimeError("Strategy returned an empty sequence of weights.")

    return weights
