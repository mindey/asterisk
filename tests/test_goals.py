from __future__ import annotations

import pytest

from asterisk.goals import (
    AtLeast,
    AtMost,
    Between,
    CloseTo,
    Criterion,
    Equals,
    Goal,
    OneOf,
)
from asterisk.state import Assertion, State


def test_target_losses_are_explicit_and_dimensionless() -> None:
    assert Equals("yes").evaluate("yes").loss == 0
    assert Equals("yes").evaluate("no").loss == 1
    assert AtLeast(20, scale=5).evaluate(15).loss == 1
    assert AtMost(10, scale=2).evaluate(14).loss == 2
    assert Between(20, 22, scale=2).evaluate(18).loss == 1
    assert CloseTo(100, tolerance=10).evaluate(115).loss == 1.5
    assert OneOf(["a", "b"]).evaluate("b").satisfied


def test_goal_evaluates_weighted_loss_coverage_and_units() -> None:
    state = State(
        [
            Assertion("room:office", "schema:temperature", 18, unit="ucum:Cel"),
            Assertion("room:office", "schema:occupied", True),
        ]
    )
    goal = Goal(
        [
            Criterion(
                "room:office",
                "schema:temperature",
                Between(20, 22, scale=2),
                weight=2,
                unit="ucum:Cel",
            ),
            Criterion("room:office", "schema:occupied", Equals(True), weight=1),
            Criterion("room:office", "schema:air-quality", AtMost(50), weight=1),
        ],
        label="comfortable office",
    )
    assessment = goal.evaluate(state)
    assert assessment.loss == pytest.approx((2 * 1 + 1 * 0 + 1 * 1) / 4)
    assert assessment.coverage == pytest.approx(3 / 4)
    assert not assessment.satisfied
    assert assessment.utility == pytest.approx(1 / 1.75)


def test_unit_mismatch_is_visible() -> None:
    state = State([Assertion("x:1", "measure:length", 1, unit="ucum:m")])
    criterion = Criterion(
        "x:1",
        "measure:length",
        AtLeast(100),
        unit="ucum:cm",
    )
    result = criterion.evaluate(state)
    assert not result.satisfied
    assert "unit mismatch" in result.reason


def test_goal_roundtrip_preserves_semantics() -> None:
    goal = Goal(
        [Criterion("room:office", "schema:temperature", Between(20, 22))],
        identifier="goal:comfort",
        metadata={"owner": "team"},
    )
    restored = Goal.from_dict(goal.to_dict())
    state = State([Assertion("room:office", "schema:temperature", 21)])
    assert restored.identifier == goal.identifier
    assert restored.evaluate(state).loss == goal.evaluate(state).loss


def test_one_of_rejects_accidental_string_iteration() -> None:
    with pytest.raises(TypeError):
        OneOf("abc")
