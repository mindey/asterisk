from __future__ import annotations

import pytest

from asterisk import (
    Action,
    Assertion,
    Between,
    Criterion,
    Effect,
    Goal,
    InapplicableAction,
    Outcome,
    Plan,
    State,
    dumps,
    loads,
)


def test_deterministic_plan_applies_actions_in_order() -> None:
    state = State([Assertion("account:cash", "finance:balance", 100)])
    earn = Action.deterministic(
        "earn",
        [Effect.add("account:cash", "finance:balance", 50)],
    )
    spend = Action.deterministic(
        "spend",
        [Effect.add("account:cash", "finance:balance", -20)],
    )
    plan = Plan("earn then spend", [earn, spend])
    scenarios = plan.simulate(state)
    assert len(scenarios) == 1
    assert scenarios[0].probability == 1
    assert scenarios[0].state.value("account:cash", "finance:balance") == 130
    assert [step.action.label for step in scenarios[0].trace] == ["earn", "spend"]


def test_uncertain_plan_multiplies_probabilities_and_assesses_goal() -> None:
    state = State([Assertion("project:one", "schema:progress", 0)])
    first = Action(
        "first experiment",
        [
            Outcome(0.5, [Effect.add("project:one", "schema:progress", 1)]),
            Outcome(0.5, [Effect.add("project:one", "schema:progress", 0)]),
        ],
    )
    second = Action(
        "second experiment",
        [
            Outcome(0.8, [Effect.add("project:one", "schema:progress", 1)]),
            Outcome(0.2, [Effect.add("project:one", "schema:progress", 0)]),
        ],
    )
    plan = Plan("two experiments", [first, second])
    scenarios = plan.simulate(state)
    assert len(scenarios) == 4
    assert sorted(item.probability for item in scenarios) == [0.1, 0.1, 0.4, 0.4]
    assert sum(item.probability for item in scenarios) == pytest.approx(1.0)

    goal = Goal([Criterion("project:one", "schema:progress", Between(2, 2, scale=1))])
    assessment = plan.assess(state, goal)
    assert assessment.expected_loss == pytest.approx(0.7)
    assert assessment.best_loss == 0
    assert assessment.worst_loss == 2


def test_plan_guards_branch_explosion_and_inapplicable_steps() -> None:
    state = State([Assertion("x:1", "p:value", 0)])
    branch = Action(
        "branch",
        [
            Outcome(0.5, [Effect.add("x:1", "p:value", 1)]),
            Outcome(0.5, [Effect.add("x:1", "p:value", 2)]),
        ],
    )
    with pytest.raises(RuntimeError, match="max_scenarios"):
        Plan("too many", [branch, branch]).simulate(state, max_scenarios=3)

    unavailable = Action.deterministic(
        "unavailable",
        preconditions=[Criterion("x:1", "p:ready", Between(1, 1))],
    )
    with pytest.raises(InapplicableAction, match="cannot apply"):
        Plan("blocked", [unavailable]).simulate(state)


def test_plan_roundtrips_through_json() -> None:
    plan = Plan(
        "increment",
        [Action.deterministic("add", [Effect.add("x:1", "p:value", 1)])],
        identifier="plan:increment",
    )
    restored = loads(dumps(plan))
    assert isinstance(restored, Plan)
    assert restored.to_dict() == plan.to_dict()
