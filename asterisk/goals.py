"""Explicit, inspectable goal criteria and dimensionless loss functions."""

from __future__ import annotations

import math
from dataclasses import dataclass
from numbers import Real
from typing import Any

from .data import FrozenMap, Identifier, content_id, freeze_json, thaw_json
from .state import Assertion, Coordinate, State


def _number(value: Any, *, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, Real):
        raise TypeError(f"{name} must be a real number")
    result = float(value)
    if not math.isfinite(result):
        raise ValueError(f"{name} must be finite")
    return result


def _positive(value: Any, *, name: str) -> float:
    result = _number(value, name=name)
    if result <= 0:
        raise ValueError(f"{name} must be positive")
    return result


@dataclass(frozen=True)
class TargetResult:
    """The result of comparing one present value with a target."""

    satisfied: bool
    loss: float
    distance: float | None
    expected: Any
    actual: Any
    reason: str


class Target:
    """Base class for serializable state targets."""

    kind = "target"

    def evaluate(self, actual: Any) -> TargetResult:
        raise NotImplementedError

    def to_dict(self) -> dict[str, Any]:
        raise NotImplementedError


@dataclass(frozen=True, init=False)
class Equals(Target):
    kind = "equals"
    expected: Any

    def __init__(self, expected: Any) -> None:
        object.__setattr__(self, "expected", freeze_json(expected))

    def evaluate(self, actual: Any) -> TargetResult:
        frozen_actual = freeze_json(actual)
        satisfied = frozen_actual == self.expected
        return TargetResult(
            satisfied=satisfied,
            loss=0.0 if satisfied else 1.0,
            distance=0.0 if satisfied else None,
            expected=thaw_json(self.expected),
            actual=thaw_json(frozen_actual),
            reason="equal" if satisfied else "not equal",
        )

    def to_dict(self) -> dict[str, Any]:
        return {"kind": self.kind, "expected": thaw_json(self.expected)}


@dataclass(frozen=True, init=False)
class OneOf(Target):
    kind = "one_of"
    options: tuple[Any, ...]

    def __init__(self, options: Any) -> None:
        if isinstance(options, (str, bytes)):
            raise TypeError("OneOf options must be a sequence, not text")
        frozen = freeze_json(list(options))
        if not frozen:
            raise ValueError("OneOf requires at least one option")
        object.__setattr__(self, "options", frozen)

    def evaluate(self, actual: Any) -> TargetResult:
        frozen_actual = freeze_json(actual)
        satisfied = frozen_actual in self.options
        return TargetResult(
            satisfied=satisfied,
            loss=0.0 if satisfied else 1.0,
            distance=0.0 if satisfied else None,
            expected=[thaw_json(item) for item in self.options],
            actual=thaw_json(frozen_actual),
            reason="allowed option" if satisfied else "outside allowed options",
        )

    def to_dict(self) -> dict[str, Any]:
        return {"kind": self.kind, "options": [thaw_json(item) for item in self.options]}


@dataclass(frozen=True, init=False)
class AtLeast(Target):
    kind = "at_least"
    minimum: float
    scale: float

    def __init__(self, minimum: Real, *, scale: Real = 1.0) -> None:
        object.__setattr__(self, "minimum", _number(minimum, name="minimum"))
        object.__setattr__(self, "scale", _positive(scale, name="scale"))

    def evaluate(self, actual: Any) -> TargetResult:
        try:
            number = _number(actual, name="actual")
        except (TypeError, ValueError):
            return TargetResult(False, 1.0, None, self.minimum, actual, "not numeric")
        distance = max(0.0, self.minimum - number)
        return TargetResult(
            distance == 0.0,
            distance / self.scale,
            distance,
            self.minimum,
            number,
            "at least minimum" if distance == 0.0 else "below minimum",
        )

    def to_dict(self) -> dict[str, Any]:
        return {"kind": self.kind, "minimum": self.minimum, "scale": self.scale}


@dataclass(frozen=True, init=False)
class AtMost(Target):
    kind = "at_most"
    maximum: float
    scale: float

    def __init__(self, maximum: Real, *, scale: Real = 1.0) -> None:
        object.__setattr__(self, "maximum", _number(maximum, name="maximum"))
        object.__setattr__(self, "scale", _positive(scale, name="scale"))

    def evaluate(self, actual: Any) -> TargetResult:
        try:
            number = _number(actual, name="actual")
        except (TypeError, ValueError):
            return TargetResult(False, 1.0, None, self.maximum, actual, "not numeric")
        distance = max(0.0, number - self.maximum)
        return TargetResult(
            distance == 0.0,
            distance / self.scale,
            distance,
            self.maximum,
            number,
            "at most maximum" if distance == 0.0 else "above maximum",
        )

    def to_dict(self) -> dict[str, Any]:
        return {"kind": self.kind, "maximum": self.maximum, "scale": self.scale}


@dataclass(frozen=True, init=False)
class Between(Target):
    kind = "between"
    lower: float
    upper: float
    scale: float

    def __init__(
        self,
        lower: Real,
        upper: Real,
        *,
        scale: Real | None = None,
    ) -> None:
        normalized_lower = _number(lower, name="lower")
        normalized_upper = _number(upper, name="upper")
        if normalized_lower > normalized_upper:
            raise ValueError("lower cannot exceed upper")
        default_scale = normalized_upper - normalized_lower
        normalized_scale = (
            max(default_scale, 1.0) if scale is None else _positive(scale, name="scale")
        )
        object.__setattr__(self, "lower", normalized_lower)
        object.__setattr__(self, "upper", normalized_upper)
        object.__setattr__(self, "scale", normalized_scale)

    def evaluate(self, actual: Any) -> TargetResult:
        try:
            number = _number(actual, name="actual")
        except (TypeError, ValueError):
            return TargetResult(
                False,
                1.0,
                None,
                [self.lower, self.upper],
                actual,
                "not numeric",
            )
        if number < self.lower:
            distance = self.lower - number
            reason = "below range"
        elif number > self.upper:
            distance = number - self.upper
            reason = "above range"
        else:
            distance = 0.0
            reason = "inside range"
        return TargetResult(
            distance == 0.0,
            distance / self.scale,
            distance,
            [self.lower, self.upper],
            number,
            reason,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "lower": self.lower,
            "upper": self.upper,
            "scale": self.scale,
        }


@dataclass(frozen=True, init=False)
class CloseTo(Target):
    kind = "close_to"
    expected: float
    tolerance: float

    def __init__(self, expected: Real, *, tolerance: Real) -> None:
        object.__setattr__(self, "expected", _number(expected, name="expected"))
        object.__setattr__(self, "tolerance", _positive(tolerance, name="tolerance"))

    def evaluate(self, actual: Any) -> TargetResult:
        try:
            number = _number(actual, name="actual")
        except (TypeError, ValueError):
            return TargetResult(False, 1.0, None, self.expected, actual, "not numeric")
        distance = abs(number - self.expected)
        return TargetResult(
            distance <= self.tolerance,
            distance / self.tolerance,
            distance,
            self.expected,
            number,
            "within tolerance" if distance <= self.tolerance else "outside tolerance",
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "expected": self.expected,
            "tolerance": self.tolerance,
        }


def target_from_dict(value: dict[str, Any]) -> Target:
    kind = value.get("kind")
    if kind == Equals.kind:
        return Equals(value.get("expected"))
    if kind == OneOf.kind:
        return OneOf(value.get("options", []))
    if kind == AtLeast.kind:
        return AtLeast(value["minimum"], scale=value.get("scale", 1.0))
    if kind == AtMost.kind:
        return AtMost(value["maximum"], scale=value.get("scale", 1.0))
    if kind == Between.kind:
        return Between(value["lower"], value["upper"], scale=value.get("scale"))
    if kind == CloseTo.kind:
        return CloseTo(value["expected"], tolerance=value["tolerance"])
    raise ValueError(f"Unknown target kind: {kind!r}")


@dataclass(frozen=True)
class CriterionAssessment:
    criterion: Criterion
    assertion: Assertion | None
    present: bool
    satisfied: bool
    loss: float
    distance: float | None
    reason: str


@dataclass(frozen=True, init=False)
class Criterion:
    """A weighted target at a subject-predicate coordinate."""

    coordinate: Coordinate
    target: Target
    weight: float
    missing_loss: float
    unit: Identifier | None
    modalities: tuple[str, ...]
    label: str | None

    def __init__(
        self,
        subject: Identifier | str,
        predicate: Identifier | str,
        target: Target,
        *,
        weight: Real = 1.0,
        missing_loss: Real = 1.0,
        unit: Identifier | str | None = None,
        modalities: tuple[str, ...] | list[str] = (),
        label: str | None = None,
    ) -> None:
        if not isinstance(target, Target):
            raise TypeError("criterion target must be a Target")
        normalized_weight = _positive(weight, name="weight")
        normalized_missing = _number(missing_loss, name="missing_loss")
        if normalized_missing < 0:
            raise ValueError("missing_loss cannot be negative")
        object.__setattr__(self, "coordinate", Coordinate(subject, predicate))
        object.__setattr__(self, "target", target)
        object.__setattr__(self, "weight", normalized_weight)
        object.__setattr__(self, "missing_loss", normalized_missing)
        object.__setattr__(
            self,
            "unit",
            None if unit is None else Identifier.parse(unit, default_namespace="unit"),
        )
        object.__setattr__(self, "modalities", tuple(modalities))
        object.__setattr__(self, "label", label)

    @property
    def subject(self) -> Identifier:
        return self.coordinate.subject

    @property
    def predicate(self) -> Identifier:
        return self.coordinate.predicate

    def evaluate(self, state: State) -> CriterionAssessment:
        assertion = state.assertion(self.subject, self.predicate)
        if assertion is None:
            return CriterionAssessment(
                self,
                None,
                False,
                False,
                self.missing_loss,
                None,
                "missing assertion",
            )
        if self.modalities and assertion.modality not in self.modalities:
            return CriterionAssessment(
                self,
                assertion,
                False,
                False,
                self.missing_loss,
                None,
                f"modality {assertion.modality!r} is not allowed",
            )
        if self.unit is not None and assertion.unit != self.unit:
            return CriterionAssessment(
                self,
                assertion,
                True,
                False,
                self.missing_loss,
                None,
                f"unit mismatch: expected {self.unit}, got {assertion.unit}",
            )
        result = self.target.evaluate(thaw_json(assertion.value))
        return CriterionAssessment(
            self,
            assertion,
            True,
            result.satisfied,
            result.loss,
            result.distance,
            result.reason,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "subject": str(self.subject),
            "predicate": str(self.predicate),
            "target": self.target.to_dict(),
            "weight": self.weight,
            "missing_loss": self.missing_loss,
            "unit": None if self.unit is None else str(self.unit),
            "modalities": list(self.modalities),
            "label": self.label,
        }

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> Criterion:
        return cls(
            value["subject"],
            value["predicate"],
            target_from_dict(value["target"]),
            weight=value.get("weight", 1.0),
            missing_loss=value.get("missing_loss", 1.0),
            unit=value.get("unit"),
            modalities=value.get("modalities", []),
            label=value.get("label"),
        )


@dataclass(frozen=True)
class Assessment:
    """A transparent vector evaluation of a state against a goal."""

    goal: Goal
    state: State
    criteria: tuple[CriterionAssessment, ...]
    loss: float
    coverage: float
    satisfied: bool

    @property
    def utility(self) -> float:
        """A monotonic convenience transform; ranking is fundamentally by loss."""
        return 1.0 / (1.0 + self.loss)


@dataclass(frozen=True, init=False)
class Goal:
    """A collection of weighted criteria; lower aggregate loss is better."""

    identifier: Identifier
    criteria: tuple[Criterion, ...]
    label: str | None
    metadata: FrozenMap

    def __init__(
        self,
        criteria: tuple[Criterion, ...] | list[Criterion],
        *,
        identifier: Identifier | str | None = None,
        label: str | None = None,
        metadata: dict[str, Any] | FrozenMap | None = None,
    ) -> None:
        normalized_criteria = tuple(criteria)
        if any(not isinstance(item, Criterion) for item in normalized_criteria):
            raise TypeError("Goal criteria must be Criterion objects")
        payload = {
            "criteria": [item.to_dict() for item in normalized_criteria],
            "label": label,
            "metadata": FrozenMap(metadata or {}).to_dict(),
        }
        normalized_identifier = (
            Identifier("goal", content_id(payload).split(":", 1)[1])
            if identifier is None
            else Identifier.parse(identifier, default_namespace="goal")
        )
        object.__setattr__(self, "identifier", normalized_identifier)
        object.__setattr__(self, "criteria", normalized_criteria)
        object.__setattr__(self, "label", label)
        object.__setattr__(self, "metadata", FrozenMap(metadata or {}))

    def evaluate(self, state: State) -> Assessment:
        results = tuple(criterion.evaluate(state) for criterion in self.criteria)
        total_weight = sum(result.criterion.weight for result in results)
        if total_weight:
            loss = sum(result.loss * result.criterion.weight for result in results) / total_weight
            coverage = (
                sum(result.criterion.weight for result in results if result.present) / total_weight
            )
        else:
            loss = 0.0
            coverage = 1.0
        return Assessment(
            self,
            state,
            results,
            loss,
            coverage,
            all(result.satisfied for result in results),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "$type": "goal",
            "identifier": str(self.identifier),
            "label": self.label,
            "criteria": [item.to_dict() for item in self.criteria],
            "metadata": self.metadata.to_dict(),
        }

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> Goal:
        return cls(
            [Criterion.from_dict(item) for item in value.get("criteria", [])],
            identifier=value.get("identifier"),
            label=value.get("label"),
            metadata=value.get("metadata"),
        )
