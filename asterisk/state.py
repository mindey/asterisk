"""Immutable world states built from attributable assertions."""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from numbers import Real
from typing import Any

from .concepts import OBSERVED, Entity, Evidence
from .data import FrozenMap, Identifier, content_id, freeze_json, thaw_json


class StateConflict(ValueError):
    """Two different assertions occupy the same state coordinate."""


@dataclass(frozen=True, order=True, init=False)
class Coordinate:
    """A subject-predicate coordinate in a state."""

    subject: Identifier
    predicate: Identifier

    def __init__(
        self,
        subject: Identifier | str,
        predicate: Identifier | str,
    ) -> None:
        object.__setattr__(
            self,
            "subject",
            Identifier.parse(subject, default_namespace="entity"),
        )
        object.__setattr__(
            self,
            "predicate",
            Identifier.parse(predicate, default_namespace="attribute"),
        )

    def __str__(self) -> str:
        return f"{self.subject}/{self.predicate}"


@dataclass(frozen=True, init=False)
class Assertion:
    """One value asserted at a coordinate, with modality and provenance."""

    coordinate: Coordinate
    value: Any
    unit: Identifier | None
    modality: str
    confidence: float | None
    evidence: tuple[Evidence, ...]
    metadata: FrozenMap

    def __init__(
        self,
        subject: Identifier | str,
        predicate: Identifier | str,
        value: Any,
        *,
        unit: Identifier | str | None = None,
        modality: str = OBSERVED,
        confidence: float | None = None,
        evidence: Iterable[Evidence] = (),
        metadata: dict[str, Any] | FrozenMap | None = None,
    ) -> None:
        if not modality or modality.strip() != modality:
            raise ValueError("Modality must be a non-empty normalized string")
        if confidence is not None and not 0.0 <= float(confidence) <= 1.0:
            raise ValueError("Confidence must be between 0 and 1")
        object.__setattr__(self, "coordinate", Coordinate(subject, predicate))
        object.__setattr__(self, "value", freeze_json(value))
        object.__setattr__(
            self,
            "unit",
            None if unit is None else Identifier.parse(unit, default_namespace="unit"),
        )
        object.__setattr__(self, "modality", modality)
        object.__setattr__(self, "confidence", None if confidence is None else float(confidence))
        object.__setattr__(self, "evidence", tuple(evidence))
        object.__setattr__(self, "metadata", FrozenMap(metadata or {}))

    @property
    def subject(self) -> Identifier:
        return self.coordinate.subject

    @property
    def predicate(self) -> Identifier:
        return self.coordinate.predicate

    def to_dict(self) -> dict[str, Any]:
        return {
            "$type": "assertion",
            "subject": str(self.subject),
            "predicate": str(self.predicate),
            "value": thaw_json(self.value),
            "unit": None if self.unit is None else str(self.unit),
            "modality": self.modality,
            "confidence": self.confidence,
            "evidence": [item.to_dict() for item in self.evidence],
            "metadata": self.metadata.to_dict(),
        }

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> Assertion:
        return cls(
            value["subject"],
            value["predicate"],
            value.get("value"),
            unit=value.get("unit"),
            modality=value.get("modality", OBSERVED),
            confidence=value.get("confidence"),
            evidence=[Evidence.from_dict(item) for item in value.get("evidence", [])],
            metadata=value.get("metadata"),
        )


@dataclass(frozen=True)
class Change:
    """A coordinate-level difference between two states."""

    coordinate: Coordinate
    before: Assertion | None
    after: Assertion | None

    @property
    def numeric_delta(self) -> float | None:
        if self.before is None or self.after is None:
            return None
        if self.before.unit != self.after.unit:
            return None
        if isinstance(self.before.value, bool) or isinstance(self.after.value, bool):
            return None
        if isinstance(self.before.value, Real) and isinstance(self.after.value, Real):
            return float(self.after.value) - float(self.before.value)
        return None


@dataclass(frozen=True)
class StateDelta:
    """The complete set of differences between two immutable states."""

    changes: tuple[Change, ...]

    @property
    def added(self) -> tuple[Change, ...]:
        return tuple(change for change in self.changes if change.before is None)

    @property
    def removed(self) -> tuple[Change, ...]:
        return tuple(change for change in self.changes if change.after is None)

    @property
    def modified(self) -> tuple[Change, ...]:
        return tuple(
            change
            for change in self.changes
            if change.before is not None and change.after is not None
        )

    def __bool__(self) -> bool:
        return bool(self.changes)


class State:
    """An immutable mapping from coordinates to effective assertions."""

    __slots__ = ("_assertions", "_by_coordinate")

    def __init__(
        self,
        assertions: Iterable[Assertion] = (),
        *,
        conflict: str = "error",
    ) -> None:
        if conflict not in {"error", "first", "last"}:
            raise ValueError("conflict must be 'error', 'first', or 'last'")
        by_coordinate: dict[Coordinate, Assertion] = {}
        for assertion in assertions:
            if not isinstance(assertion, Assertion):
                raise TypeError("State accepts Assertion objects")
            existing = by_coordinate.get(assertion.coordinate)
            if existing is not None and existing != assertion:
                if conflict == "error":
                    raise StateConflict(f"Conflicting assertions at {assertion.coordinate}")
                if conflict == "first":
                    continue
            by_coordinate[assertion.coordinate] = assertion
        self._by_coordinate = by_coordinate
        self._assertions = tuple(
            assertion
            for _, assertion in sorted(
                by_coordinate.items(),
                key=lambda item: (str(item[0].subject), str(item[0].predicate)),
            )
        )

    @property
    def assertions(self) -> tuple[Assertion, ...]:
        return self._assertions

    def __iter__(self) -> Iterator[Assertion]:
        return iter(self._assertions)

    def __len__(self) -> int:
        return len(self._assertions)

    def __bool__(self) -> bool:
        return bool(self._assertions)

    def __eq__(self, other: object) -> bool:
        return isinstance(other, State) and self._assertions == other._assertions

    def __repr__(self) -> str:
        return f"State({list(self._assertions)!r})"

    def assertion(
        self,
        subject: Identifier | str,
        predicate: Identifier | str,
    ) -> Assertion | None:
        return self._by_coordinate.get(Coordinate(subject, predicate))

    def value(
        self,
        subject: Identifier | str,
        predicate: Identifier | str,
        default: Any = None,
    ) -> Any:
        assertion = self.assertion(subject, predicate)
        return default if assertion is None else thaw_json(assertion.value)

    def select(
        self,
        *,
        subject: Identifier | str | None = None,
        predicate: Identifier | str | None = None,
        modality: str | None = None,
    ) -> tuple[Assertion, ...]:
        normalized_subject = (
            None if subject is None else Identifier.parse(subject, default_namespace="entity")
        )
        normalized_predicate = (
            None
            if predicate is None
            else Identifier.parse(predicate, default_namespace="attribute")
        )
        return tuple(
            assertion
            for assertion in self._assertions
            if (normalized_subject is None or assertion.subject == normalized_subject)
            and (normalized_predicate is None or assertion.predicate == normalized_predicate)
            and (modality is None or assertion.modality == modality)
        )

    def with_assertion(self, assertion: Assertion) -> State:
        return State((*self._assertions, assertion), conflict="last")

    def without(
        self,
        subject: Identifier | str,
        predicate: Identifier | str,
    ) -> State:
        coordinate = Coordinate(subject, predicate)
        return State(
            assertion for assertion in self._assertions if assertion.coordinate != coordinate
        )

    def overlay(self, other: State) -> State:
        return State((*self._assertions, *other._assertions), conflict="last")

    def diff(self, other: State) -> StateDelta:
        coordinates = set(self._by_coordinate) | set(other._by_coordinate)
        changes = []
        for coordinate in sorted(
            coordinates,
            key=lambda item: (str(item.subject), str(item.predicate)),
        ):
            before = self._by_coordinate.get(coordinate)
            after = other._by_coordinate.get(coordinate)
            if before != after:
                changes.append(Change(coordinate, before, after))
        return StateDelta(tuple(changes))

    @classmethod
    def from_entities(
        cls,
        entities: Iterable[Entity],
        *,
        include_type: bool = True,
        conflict: str = "error",
    ) -> State:
        assertions: list[Assertion] = []
        for entity in entities:
            if include_type:
                assertions.append(
                    Assertion(
                        entity.subject,
                        "rdf:type",
                        str(entity.concept.identifier),
                        modality=entity.modality,
                        confidence=entity.confidence,
                        evidence=entity.evidence,
                    )
                )
            for attribute, value in entity.attributes.items():
                assertions.append(
                    Assertion(
                        entity.subject,
                        attribute,
                        thaw_json(value),
                        modality=entity.modality,
                        confidence=entity.confidence,
                        evidence=entity.evidence,
                    )
                )
        return cls(assertions, conflict=conflict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "$type": "state",
            "assertions": [assertion.to_dict() for assertion in self._assertions],
        }

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> State:
        return cls(Assertion.from_dict(item) for item in value.get("assertions", []))

    def content_id(self) -> str:
        return content_id(self.to_dict())
