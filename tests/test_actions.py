from __future__ import annotations

import math

import pytest

from asterisk.actions import Action, DecisionProblem, Effect, Outcome
from asterisk.goals import Between, Criterion, Equals, Goal
from asterisk.state import Assertion, State


def comfort_problem() -> tuple[State, Goal]:
    state = State(
        [
            Assertion("room:office", "schema:temperature", 18, unit="ucum:Cel"),
            Assertion("room:office", "schema:heater-ready", True),
        ]
    )
    goal = Goal(
        [
            Criterion(
                "room:office",
                "schema:temperature",
                Between(20, 22, scale=2),
                unit="ucum:Cel",
            )
        ]
    )
    return state, goal


def test_deterministic_actions_can_be_ranked_by_goal_loss() -> None:
    state, goal = comfort_problem()
    heat = Action.deterministic(
        "heat room",
        [Effect.set("room:office", "schema:temperature", 21, unit="ucum:Cel")],
        preconditions=[Criterion("room:office", "schema:heater-ready", Equals(True))],
    )
    wait = Action.deterministic("wait")

    ranked = DecisionProblem(state, goal, [wait, heat]).rank()
    assert ranked[0].action == heat
    assert ranked[0].expected_loss == 0
    assert ranked[1].action == wait
    assert ranked[1].expected_loss == 1


def test_probabilistic_action_exposes_expected_worst_and_variance() -> None:
    state, goal = comfort_problem()
    uncertain = Action(
        "uncertain heater",
        [
            Outcome(
                0.8,
                [Effect.set("room:office", "schema:temperature", 21, unit="ucum:Cel")],
                label="works",
            ),
            Outcome(
                0.2,
                [Effect.set("room:office", "schema:temperature", 10, unit="ucum:Cel")],
                label="fails badly",
            ),
        ],
    )
    assessment = uncertain.assess(state, goal)
    assert assessment.expected_loss == pytest.approx(1.0)
    assert assessment.best_loss == 0
    assert assessment.worst_loss == 5
    assert assessment.risk == pytest.approx(4.0)
    assert assessment.loss_standard_deviation == pytest.approx(2.0)


def test_inapplicable_action_ranks_after_applicable_actions() -> None:
    state, goal = comfort_problem()
    unavailable = Action.deterministic(
        "use unavailable device",
        [Effect.set("room:office", "schema:temperature", 21, unit="ucum:Cel")],
        preconditions=[Criterion("room:office", "schema:device-present", Equals(True))],
    )
    wait = Action.deterministic("wait")
    ranked = DecisionProblem(state, goal, [unavailable, wait]).rank()
    assert ranked[-1].action == unavailable
    assert not ranked[-1].applicable
    assert math.isinf(ranked[-1].expected_loss)


def test_add_and_remove_effects_are_explicit() -> None:
    state = State([Assertion("account:cash", "finance:balance", 100, unit="iso4217:EUR")])
    changed = Effect.add(
        "account:cash",
        "finance:balance",
        25,
        unit="iso4217:EUR",
    ).apply(state)
    assert changed.value("account:cash", "finance:balance") == 125
    removed = Effect.remove("account:cash", "finance:balance").apply(changed)
    assert removed.assertion("account:cash", "finance:balance") is None


def test_action_roundtrip_preserves_outcomes() -> None:
    action = Action(
        "coin flip",
        [
            Outcome(0.5, [Effect.set("coin:1", "schema:side", "heads")]),
            Outcome(0.5, [Effect.set("coin:1", "schema:side", "tails")]),
        ],
        identifier="action:flip",
    )
    restored = Action.from_dict(action.to_dict())
    assert restored.identifier == action.identifier
    assert restored.outcomes == action.outcomes
