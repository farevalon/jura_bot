# SPDX-FileCopyrightText: 2026 The jura_bot contributors
# SPDX-License-Identifier: EUPL-1.2
"""Evaluation metrics against values computed by hand."""

import math

import pytest

from jura_bot.eval import metrics as m
from jura_bot.eval.suites import Check

pytestmark = pytest.mark.unit


def test_recall_hit_and_reciprocal_rank() -> None:
    ranked = ["a", "b", "c", "d"]
    assert m.recall_at_k(ranked, {"b", "d"}, 2) == 0.5
    assert m.recall_at_k(ranked, {"b", "d"}, 4) == 1.0
    assert m.hit_at_k(ranked, {"c"}, 2) == 0.0
    assert m.hit_at_k(ranked, {"c"}, 3) == 1.0
    assert m.reciprocal_rank(ranked, {"c", "d"}) == pytest.approx(1 / 3)
    assert m.reciprocal_rank(ranked, {"x"}) == 0.0


def test_recall_needs_gold() -> None:
    with pytest.raises(ValueError, match="gold"):
        m.recall_at_k(["a"], set(), 1)


def test_percentile_interpolates() -> None:
    assert m.percentile([1, 2, 3, 4], 50) == 2.5
    assert m.percentile([10.0], 95) == 10.0
    assert m.percentile([1, 2, 3, 4, 5], 100) == 5
    assert math.isnan(m.percentile([], 50))


def test_mean_and_ratio_of_nothing_are_nan() -> None:
    assert math.isnan(m.mean([]))
    assert math.isnan(m.ratio(1, 0))
    assert m.ratio(3, 4) == 0.75


def test_cohen_kappa_hand_computed() -> None:
    # agree on 7 of 10 -> observed 0.7; expected 0.5*0.6 + 0.5*0.4 = 0.5 -> kappa 0.4
    a = ["y", "y", "y", "y", "y", "n", "n", "n", "n", "n"]
    b = ["y", "y", "y", "y", "n", "y", "n", "n", "n", "y"]
    assert m.cohen_kappa(a, b) == pytest.approx(0.4)
    assert m.cohen_kappa(["y", "y"], ["y", "y"]) == 1.0
    with pytest.raises(ValueError, match="same items"):
        m.cohen_kappa(["y"], [])


def test_check_fails_on_nan_and_respects_direction() -> None:
    assert Check("x", 0.9, ">=", 0.8).passed
    assert not Check("x", 0.7, ">=", 0.8).passed
    assert Check("x", 0.0, "<=", 0.0).passed
    assert not Check("x", math.nan, ">=", 0.0).passed
