# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""Metric functions, kept free of jura_bot types so they can be checked by hand."""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Hashable, Iterable, Sequence


def recall_at_k(ranked: Sequence[Hashable], gold: Iterable[Hashable], k: int) -> float:
    """Share of the gold items found among the first ``k`` ranked items."""
    wanted = set(gold)
    if not wanted:
        raise ValueError("recall@k needs at least one gold item")
    return len(wanted & set(ranked[:k])) / len(wanted)


def hit_at_k(ranked: Sequence[Hashable], gold: Iterable[Hashable], k: int) -> float:
    """1.0 if any gold item is among the first ``k`` ranked items, else 0.0."""
    return 1.0 if set(gold) & set(ranked[:k]) else 0.0


def reciprocal_rank(ranked: Sequence[Hashable], gold: Iterable[Hashable]) -> float:
    """1 / rank of the first gold item (1-based); 0.0 if none is ranked."""
    wanted = set(gold)
    for position, item in enumerate(ranked, start=1):
        if item in wanted:
            return 1.0 / position
    return 0.0


def mean(values: Iterable[float]) -> float:
    items = list(values)
    return sum(items) / len(items) if items else math.nan


def ratio(part: int, whole: int) -> float:
    return part / whole if whole else math.nan


def percentile(values: Iterable[float], q: float) -> float:
    """Linear-interpolation percentile (``q`` in [0, 100]); NaN for no values."""
    items = sorted(values)
    if not items:
        return math.nan
    if not 0 <= q <= 100:
        raise ValueError("q must be in [0, 100]")
    position = (len(items) - 1) * q / 100
    low, high = math.floor(position), math.ceil(position)
    return items[low] + (items[high] - items[low]) * (position - low)


def cohen_kappa(a: Sequence[Hashable], b: Sequence[Hashable]) -> float:
    """Cohen's kappa for two raters over the same items (1.0 when both agree on one label)."""
    if len(a) != len(b):
        raise ValueError("both raters must label the same items")
    if not a:
        return math.nan
    n = len(a)
    observed = sum(x == y for x, y in zip(a, b, strict=True)) / n
    count_a, count_b = Counter(a), Counter(b)
    expected = sum(count_a[label] * count_b[label] for label in count_a) / (n * n)
    if expected == 1.0:
        return 1.0
    return (observed - expected) / (1.0 - expected)
