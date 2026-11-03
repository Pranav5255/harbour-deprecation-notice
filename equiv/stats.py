"""Uncertainty for small samples. Stdlib only.

Tens to low hundreds of cases is not a statistical trial: every rate we publish carries an
interval, and paired comparisons use the paired test rather than two independent proportions.
"""
from __future__ import annotations

import math
import random
from typing import Iterable, Sequence


def wilson(successes: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """Wilson score interval for a proportion. (0, 1) when n is 0."""
    if n == 0:
        return (0.0, 1.0)
    p = successes / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return (max(0.0, centre - half), min(1.0, centre + half))


def proportion(successes: int, n: int) -> dict[str, float | int | None]:
    lo, hi = wilson(successes, n)
    return {"k": successes, "n": n, "rate": (successes / n) if n else None,
            "ci95": [round(lo, 4), round(hi, 4)],
            "se": math.sqrt((successes / n) * (1 - successes / n) / n) if n else None}


def mcnemar_exact(b: int, c: int) -> float:
    """Two-sided exact McNemar p-value from the discordant counts b (old only) and c (new only)."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return min(1.0, 2 * tail)


def paired_difference(old: Sequence[bool], new: Sequence[bool]) -> dict[str, float | int]:
    """Paired success difference new - old with its standard error and the McNemar test."""
    if len(old) != len(new):
        raise ValueError("paired samples must be the same length")
    n = len(old)
    b = sum(1 for o, x in zip(old, new) if o and not x)   # regressions
    c = sum(1 for o, x in zip(old, new) if x and not o)   # improvements
    diff = (c - b) / n if n else 0.0
    # Variance of the mean of paired differences d_i in {-1, 0, 1}.
    var = ((b + c) / n - diff * diff) / n if n else 0.0
    se = math.sqrt(max(var, 0.0))
    return {"n": n, "old_only": b, "new_only": c, "diff": round(diff, 4), "se": round(se, 4),
            "ci95": [round(diff - 1.96 * se, 4), round(diff + 1.96 * se, 4)],
            "mcnemar_p": round(mcnemar_exact(b, c), 4)}


def bootstrap_mean(values: Sequence[float], iters: int = 2000, seed: int = 20260915) -> list[float]:
    """Percentile bootstrap 95% interval of a mean over cases (deterministic seed)."""
    if not values:
        return [0.0, 1.0]
    rng = random.Random(seed)
    n = len(values)
    means = sorted(sum(values[rng.randrange(n)] for _ in range(n)) / n for _ in range(iters))
    return [round(means[int(0.025 * iters)], 4), round(means[int(0.975 * iters) - 1], 4)]


def percentile(values: Iterable[float], q: float) -> float | None:
    """Nearest-rank percentile (the method we report for p95 latency)."""
    data = sorted(values)
    if not data:
        return None
    rank = max(1, math.ceil(q / 100 * len(data)))
    return data[rank - 1]
