"""Actions, probabilistic outcomes, and transparent decision comparison."""

from __future__ import annotations

import math
from dataclasses import dataclass
from numbers import Real
from typing import Any

from .concepts import PREDICTED, Evidence
from .data import FrozenMap, Identifier, content_id, freeze_json, thaw_json
from .goals import Assessment, Criterion, CriterionAssessment, Goal
from .state import Assertion, Coordinate, State

SET = "set"
ADD = "add"
REMOVE = "remove"


class InapplicableAction(RuntimeError):
    """An action's preconditions are not satisfied by the supplied state."""


def _probability(value: Real) -> float:
    if isinstance(value, bool) or not isinstance(value, Real):
        raise TypeError("probability must be a real number")
    result = float(value)
    if not math.isfinite(result) or not 0.0 < result <= 1.0:
        raise ValueError("probability must be finite and in (0, 1]")
    return result


def _confidence(value: float | None) -> float | None:
    if value is None:
        return None
    result = float(value)
    if not 0.0 <= result <= 1.0:
        raise ValueError("confidence must be between 0 and 1")
    return result


@dataclass(frozen=True, init=False)
class Effect:
    """A deterministic coordinate mutation inside one action outcome."""

    coordinate: Coordinate
    operation: str
    value: Any
    unit: Identifier | None
    modality: str | None
    confidence: float | None
    evidence: tuple[Evidence, ...]
    metadata: FrozenMap

    def __init__(
        self,
        subject: Identifier | str,
        predicate: Identifier | str,
        value: Any = None,
        *,
        operation: str = SET,
        unit: Identifier | str | None = None,
        modality: str | None = PREDICTED,
        confidence: float | None = None,
        evidence: tuple[Evidence, ...] | list[Evidence] = (),
        metadata: dict[str, Any] | FrozenMap | None = None,
    ) -> None:
        if operation not in {SET, ADD, REMOVE}:
            raise ValueError(f"Unknown effect operation: {operation!r}")
        if operation == REMOVE and value is not None:
            raise ValueError("remove effects do not take a value")
        if modality is not None and (not modality or modality.strip() != modality):
            raise ValueError("modality must be normalized text or None")
        object.__setattr__(self, "coordinate", Coordinate(subject, predicate))
        object.__setattr__(self, "operation", operation)
        object.__setattr__(self, "value", None if operation == REMOVE else freeze_json(value))
        object.__setattr__(
            self,
            "unit",
            None if unit is None else Identifier.parse(unit, default_namespace="unit"),
        )
        object.__setattr__(self, "modality", modality)
        object.__setattr__(self, "confidence", _confidence(confidence))
        object.__setattr__(self, "evidence", tuple(evidence))
        object.__setattr__(self, "metadata", FrozenMap(metadata or {}))

    @classmethod
    def set(
        cls,
        subject: Identifier | str,
        predicate: Identifier | str,
        value: Any,
        **kwargs: Any,
    ) -> Effect:
        return cls(subject, predicate, value, operation=SET, **kwargs)

    @classmethod
    def add(
        cls,
        subject: Identifier | str,
        predicate: Identifier | str,
        value: Real,
        **kwargs: Any,
    ) -> Effect:
        return cls(subject, predicate, value, operation=ADD, **kwargs)

    @classmethod
    def remove(
        cls,
        subject: Identifier | str,
        predicate: Identifier | str,
    ) -> Effect:
        return cls(subject, predicate, operation=REMOVE, modality=None)

    def apply(self, state: State) -> State:
        if self.operation == REMOVE:
            return state.without(self.coordinate.subject, self.coordinate.predicate)

        existing = state.assertion(self.coordinate.subject, self.coordinate.predicate)
        value = thaw_json(self.value)
        unit = self.unit
        modality = self.modality or (existing.modality if existing else PREDICTED)
        confidence = (
            self.confidence
            if self.confidence is not None
            else (existing.confidence if existing else None)
        )
        evidence = self.evidence or (existing.evidence if existing else ())
        metadata = (
            self.metadata if self.metadata else (existing.metadata if existing else FrozenMap())
        )

        if self.operation == ADD:
            if existing is None:
                raise ValueError(f"Cannot add to missing coordinate {self.coordinate}")
            if isinstance(existing.value, bool) or isinstance(value, bool):
                raise TypeError("add effects require numeric values")
            if not isinstance(existing.value, Real) or not isinstance(value, Real):
                raise TypeError("add effects require numeric values")
            if unit is not None and existing.unit is not None and unit != existing.unit:
                raise ValueError(
                    f"Cannot add units {unit} and {existing.unit} at {self.coordinate}"
                )
            unit = unit or existing.unit
            value = float(existing.value) + float(value)

        assertion = Assertion(
            self.coordinate.subject,
            self.coordinate.predicate,
            value,
            unit=unit,
            modality=modality,
            confidence=confidence,
            evidence=evidence,
            metadata=metadata,
        )
        return state.with_assertion(assertion)

    def to_dict(self) -> dict[str, Any]:
        return {
            "subject": str(self.coordinate.subject),
            "predicate": str(self.coordinate.predicate),
            "operation": self.operation,
            "value": thaw_json(self.value),
            "unit": None if self.unit is None else str(self.unit),
            "modality": self.modality,
            "confidence": self.confidence,
            "evidence": [item.to_dict() for item in self.evidence],
            "metadata": self.metadata.to_dict(),
        }

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> Effect:
        return cls(
            value["subject"],
            value["predicate"],
            value.get("value"),
            operation=value.get("operation", SET),
            unit=value.get("unit"),
            modality=value.get("modality"),
            confidence=value.get("confidence"),
            evidence=[Evidence.from_dict(item) for item in value.get("evidence", [])],
            metadata=value.get("metadata"),
        )


@dataclass(frozen=True, init=False)
class Outcome:
    """One discrete action outcome with an explicit probability."""

    probability: float
    effects: tuple[Effect, ...]
    label: str | None
    metadata: FrozenMap

    def __init__(
        self,
        probability: Real,
        effects: tuple[Effect, ...] | list[Effect] = (),
        *,
        label: str | None = None,
        metadata: dict[str, Any] | FrozenMap | None = None,
    ) -> None:
        normalized_effects = tuple(effects)
        if any(not isinstance(effect, Effect) for effect in normalized_effects):
            raise TypeError("Outcome effects must be Effect objects")
        object.__setattr__(self, "probability", _probability(probability))
        object.__setattr__(self, "effects", normalized_effects)
        object.__setattr__(self, "label", label)
        object.__setattr__(self, "metadata", FrozenMap(metadata or {}))

    def apply(self, state: State) -> State:
        result = state
        for effect in self.effects:
            result = effect.apply(result)
        return result

    def to_dict(self) -> dict[str, Any]:
        return {
            "probability": self.probability,
            "effects": [effect.to_dict() for effect in self.effects],
            "label": self.label,
            "metadata": self.metadata.to_dict(),
        }

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> Outcome:
        return cls(
            value["probability"],
            [Effect.from_dict(item) for item in value.get("effects", [])],
            label=value.get("label"),
            metadata=value.get("metadata"),
        )


@dataclass(frozen=True)
class Scenario:
    probability: float
    outcome: Outcome
    state: State


@dataclass(frozen=True)
class OutcomeAssessment:
    scenario: Scenario
    assessment: Assessment


@dataclass(frozen=True)
class ActionAssessment:
    action: Action
    applicable: bool
    preconditions: tuple[CriterionAssessment, ...]
    outcomes: tuple[OutcomeAssessment, ...]
    expected_loss: float
    best_loss: float
    worst_loss: float
    loss_variance: float

    @property
    def risk(self) -> float:
        """Downside spread above expected loss."""
        return self.worst_loss - self.expected_loss

    @property
    def loss_standard_deviation(self) -> float:
        return math.sqrt(self.loss_variance)


@dataclass(frozen=True, init=False)
class Action:
    """A possible transition with preconditions and discrete outcomes."""

    identifier: Identifier
    label: str
    preconditions: tuple[Criterion, ...]
    outcomes: tuple[Outcome, ...]
    metadata: FrozenMap

    def __init__(
        self,
        label: str,
        outcomes: tuple[Outcome, ...] | list[Outcome],
        *,
        identifier: Identifier | str | None = None,
        preconditions: tuple[Criterion, ...] | list[Criterion] = (),
        metadata: dict[str, Any] | FrozenMap | None = None,
    ) -> None:
        if not label:
            raise ValueError("Action label cannot be empty")
        normalized_outcomes = tuple(outcomes)
        if not normalized_outcomes:
            raise ValueError("Action requires at least one outcome")
        if any(not isinstance(outcome, Outcome) for outcome in normalized_outcomes):
            raise TypeError("Action outcomes must be Outcome objects")
        probability_sum = sum(outcome.probability for outcome in normalized_outcomes)
        if not math.isclose(probability_sum, 1.0, rel_tol=0.0, abs_tol=1e-9):
            raise ValueError(f"Outcome probabilities must sum to 1, got {probability_sum}")
        normalized_preconditions = tuple(preconditions)
        if any(not isinstance(item, Criterion) for item in normalized_preconditions):
            raise TypeError("Action preconditions must be Criterion objects")
        normalized_metadata = FrozenMap(metadata or {})
        payload = {
            "label": label,
            "outcomes": [outcome.to_dict() for outcome in normalized_outcomes],
            "preconditions": [item.to_dict() for item in normalized_preconditions],
            "metadata": normalized_metadata.to_dict(),
        }
        normalized_identifier = (
            Identifier("action", content_id(payload).split(":", 1)[1])
            if identifier is None
            else Identifier.parse(identifier, default_namespace="action")
        )
        object.__setattr__(self, "identifier", normalized_identifier)
        object.__setattr__(self, "label", label)
        object.__setattr__(self, "preconditions", normalized_preconditions)
        object.__setattr__(self, "outcomes", normalized_outcomes)
        object.__setattr__(self, "metadata", normalized_metadata)

    @classmethod
    def deterministic(
        cls,
        label: str,
        effects: tuple[Effect, ...] | list[Effect] = (),
        **kwargs: Any,
    ) -> Action:
        return cls(label, [Outcome(1.0, effects)], **kwargs)

    def precondition_results(self, state: State) -> tuple[CriterionAssessment, ...]:
        return tuple(criterion.evaluate(state) for criterion in self.preconditions)

    def is_applicable(self, state: State) -> bool:
        return all(result.satisfied for result in self.precondition_results(state))

    def simulate(self, state: State) -> tuple[Scenario, ...]:
        preconditions = self.precondition_results(state)
        if not all(result.satisfied for result in preconditions):
            failed = [result.reason for result in preconditions if not result.satisfied]
            raise InapplicableAction(f"{self.label}: {'; '.join(failed)}")
        return tuple(
            Scenario(outcome.probability, outcome, outcome.apply(state))
            for outcome in self.outcomes
        )

    def assess(self, state: State, goal: Goal) -> ActionAssessment:
        preconditions = self.precondition_results(state)
        applicable = all(result.satisfied for result in preconditions)
        if not applicable:
            return ActionAssessment(
                self,
                False,
                preconditions,
                (),
                math.inf,
                math.inf,
                math.inf,
                math.inf,
            )
        outcomes = tuple(
            OutcomeAssessment(scenario, goal.evaluate(scenario.state))
            for scenario in self.simulate(state)
        )
        expected = sum(result.scenario.probability * result.assessment.loss for result in outcomes)
        variance = sum(
            result.scenario.probability * (result.assessment.loss - expected) ** 2
            for result in outcomes
        )
        losses = [result.assessment.loss for result in outcomes]
        return ActionAssessment(
            self,
            True,
            preconditions,
            outcomes,
            expected,
            min(losses),
            max(losses),
            variance,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "$type": "action",
            "identifier": str(self.identifier),
            "label": self.label,
            "preconditions": [item.to_dict() for item in self.preconditions],
            "outcomes": [outcome.to_dict() for outcome in self.outcomes],
            "metadata": self.metadata.to_dict(),
        }

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> Action:
        return cls(
            value["label"],
            [Outcome.from_dict(item) for item in value.get("outcomes", [])],
            identifier=value.get("identifier"),
            preconditions=[Criterion.from_dict(item) for item in value.get("preconditions", [])],
            metadata=value.get("metadata"),
        )


@dataclass(frozen=True)
class PlanTraceStep:
    action: Action
    outcome: Outcome


@dataclass(frozen=True)
class PlanScenario:
    probability: float
    state: State
    trace: tuple[PlanTraceStep, ...]


@dataclass(frozen=True)
class PlanScenarioAssessment:
    scenario: PlanScenario
    assessment: Assessment


@dataclass(frozen=True)
class PlanAssessment:
    plan: Plan
    scenarios: tuple[PlanScenarioAssessment, ...]
    expected_loss: float
    best_loss: float
    worst_loss: float
    loss_variance: float

    @property
    def risk(self) -> float:
        return self.worst_loss - self.expected_loss

    @property
    def loss_standard_deviation(self) -> float:
        return math.sqrt(self.loss_variance)


@dataclass(frozen=True, init=False)
class Plan:
    """A sequential action program with explicit scenario branching."""

    identifier: Identifier
    label: str
    actions: tuple[Action, ...]
    metadata: FrozenMap

    def __init__(
        self,
        label: str,
        actions: tuple[Action, ...] | list[Action],
        *,
        identifier: Identifier | str | None = None,
        metadata: dict[str, Any] | FrozenMap | None = None,
    ) -> None:
        if not label:
            raise ValueError("Plan label cannot be empty")
        normalized_actions = tuple(actions)
        if any(not isinstance(action, Action) for action in normalized_actions):
            raise TypeError("Plan actions must be Action objects")
        normalized_metadata = FrozenMap(metadata or {})
        payload = {
            "label": label,
            "actions": [action.to_dict() for action in normalized_actions],
            "metadata": normalized_metadata.to_dict(),
        }
        normalized_identifier = (
            Identifier("plan", content_id(payload).split(":", 1)[1])
            if identifier is None
            else Identifier.parse(identifier, default_namespace="plan")
        )
        object.__setattr__(self, "identifier", normalized_identifier)
        object.__setattr__(self, "label", label)
        object.__setattr__(self, "actions", normalized_actions)
        object.__setattr__(self, "metadata", normalized_metadata)

    def simulate(
        self,
        state: State,
        *,
        max_scenarios: int = 10_000,
    ) -> tuple[PlanScenario, ...]:
        if max_scenarios <= 0:
            raise ValueError("max_scenarios must be positive")
        scenarios = (PlanScenario(1.0, state, ()),)
        for action in self.actions:
            expanded: list[PlanScenario] = []
            for scenario in scenarios:
                try:
                    action_scenarios = action.simulate(scenario.state)
                except InapplicableAction as exc:
                    raise InapplicableAction(
                        f"Plan {self.label!r} cannot apply {action.label!r} "
                        f"after probability-{scenario.probability:g} trace: {exc}"
                    ) from exc
                for action_scenario in action_scenarios:
                    expanded.append(
                        PlanScenario(
                            scenario.probability * action_scenario.probability,
                            action_scenario.state,
                            (
                                *scenario.trace,
                                PlanTraceStep(action, action_scenario.outcome),
                            ),
                        )
                    )
                    if len(expanded) > max_scenarios:
                        raise RuntimeError(
                            f"Plan scenario count exceeded max_scenarios={max_scenarios}"
                        )
            scenarios = tuple(expanded)
        return scenarios

    def assess(
        self,
        state: State,
        goal: Goal,
        *,
        max_scenarios: int = 10_000,
    ) -> PlanAssessment:
        scenarios = tuple(
            PlanScenarioAssessment(scenario, goal.evaluate(scenario.state))
            for scenario in self.simulate(state, max_scenarios=max_scenarios)
        )
        expected = sum(result.scenario.probability * result.assessment.loss for result in scenarios)
        variance = sum(
            result.scenario.probability * (result.assessment.loss - expected) ** 2
            for result in scenarios
        )
        losses = [result.assessment.loss for result in scenarios]
        return PlanAssessment(
            self,
            scenarios,
            expected,
            min(losses),
            max(losses),
            variance,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "$type": "plan",
            "identifier": str(self.identifier),
            "label": self.label,
            "actions": [action.to_dict() for action in self.actions],
            "metadata": self.metadata.to_dict(),
        }

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> Plan:
        return cls(
            value["label"],
            [Action.from_dict(item) for item in value.get("actions", [])],
            identifier=value.get("identifier"),
            metadata=value.get("metadata"),
        )


@dataclass(frozen=True)
class DecisionProblem:
    """A current state, a goal, and actions that may move the state."""

    state: State
    goal: Goal
    actions: tuple[Action, ...]

    def __init__(
        self,
        state: State,
        goal: Goal,
        actions: tuple[Action, ...] | list[Action],
    ) -> None:
        normalized = tuple(actions)
        if any(not isinstance(action, Action) for action in normalized):
            raise TypeError("DecisionProblem actions must be Action objects")
        object.__setattr__(self, "state", state)
        object.__setattr__(self, "goal", goal)
        object.__setattr__(self, "actions", normalized)

    def assess(self) -> tuple[ActionAssessment, ...]:
        return tuple(action.assess(self.state, self.goal) for action in self.actions)

    def rank(self) -> tuple[ActionAssessment, ...]:
        return tuple(
            sorted(
                self.assess(),
                key=lambda result: (
                    not result.applicable,
                    result.expected_loss,
                    result.worst_loss,
                    result.risk,
                    str(result.action.identifier),
                ),
            )
        )
