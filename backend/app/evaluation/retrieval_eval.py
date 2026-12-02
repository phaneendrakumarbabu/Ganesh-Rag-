import numpy as np
from typing import Dict, List, Optional, Tuple, Union
from pydantic import BaseModel


class MetricCI(BaseModel):
    mean: float
    ci_lower: float
    ci_upper: float


def compute_mrr(
    ranks_or_retrieved: Union[List[Optional[int]], List[List[str]]],
    expected_sources: Optional[List[List[str]]] = None,
) -> float:
    """Compute Mean Reciprocal Rank (MRR). Accepts list of ranks or (retrieved, expected)."""
    if expected_sources is not None:
        ranks = []
        for retrieved, expected in zip(ranks_or_retrieved, expected_sources):
            expected_set = set(expected)
            hit_rank = None
            for rank, src in enumerate(retrieved, start=1):
                if any(exp in src or src in exp for exp in expected_set):
                    hit_rank = rank
                    break
            ranks.append(hit_rank)
    else:
        ranks = ranks_or_retrieved

    if not ranks:
        return 0.0
    reciprocal_ranks = [1.0 / r if (r is not None and r > 0) else 0.0 for r in ranks]
    return float(np.mean(reciprocal_ranks))


def compute_context_precision_at_k(
    retrieved_sources: List[List[str]],
    expected_sources: List[List[str]],
    k: int = 5,
) -> float:
    """
    Context Precision@K:
    Calculates the proportion of relevant chunks in top-k, weighted by rank.
    """
    if not retrieved_sources or not expected_sources:
        return 0.0

    precisions = []
    for retrieved, expected in zip(retrieved_sources, expected_sources):
        expected_set = set(expected)
        hits = 0
        running_precisions = []

        for rank, src in enumerate(retrieved[:k], start=1):
            # Check if retrieved chunk matches any expected source tag or file
            is_relevant = any(
                exp in src or src in exp
                for exp in expected_set
            )
            if is_relevant:
                hits += 1
                running_precisions.append(hits / rank)

        if running_precisions:
            precisions.append(float(np.mean(running_precisions)))
        else:
            precisions.append(0.0)

    return float(np.mean(precisions)) if precisions else 0.0


def compute_bootstrap_ci(
    values: List[float],
    n_bootstrap: int = 1000,
    ci: float = 0.95,
    seed: int = 42,
    n_resamples: Optional[int] = None,
) -> MetricCI:
    """Compute 95% bootstrap confidence interval via resampling (§10b)."""
    if n_resamples is not None:
        n_bootstrap = n_resamples
    if not values:
        return MetricCI(mean=0.0, ci_lower=0.0, ci_upper=0.0)

    arr = np.array(values, dtype=float)
    mean_val = float(np.mean(arr))
    if len(arr) < 2:
        return MetricCI(mean=mean_val, ci_lower=mean_val, ci_upper=mean_val)

    rng = np.random.default_rng(seed)
    boot_means = []
    n = len(arr)

    for _ in range(n_bootstrap):
        sample = rng.choice(arr, size=n, replace=True)
        boot_means.append(np.mean(sample))

    alpha = (1.0 - ci) / 2.0
    lower = float(np.percentile(boot_means, alpha * 100))
    upper = float(np.percentile(boot_means, (1.0 - alpha) * 100))

    return MetricCI(
        mean=round(mean_val, 4),
        ci_lower=round(lower, 4),
        ci_upper=round(upper, 4),
    )


def compute_latency_percentiles(latencies: List[float]) -> Tuple[float, float]:
    """Compute p50 and p95 latencies in milliseconds."""
    if not latencies:
        return 0.0, 0.0
    arr = np.array(latencies, dtype=float)
    p50 = float(np.percentile(arr, 50))
    p95 = float(np.percentile(arr, 95))
    return round(p50, 2), round(p95, 2)
