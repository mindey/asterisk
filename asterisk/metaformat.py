"""Dependency-free adapters between Metaformat facts and Asterisk states."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from .concepts import OBSERVED, Evidence
from .data import content_id, thaw_json
from .state import Assertion, State


def _field(value: Any, name: str, default: Any = None) -> Any:
    if isinstance(value, Mapping):
        return value.get(name, default)
    return getattr(value, name, default)


def _origin_evidence(fact: Any) -> tuple[Evidence, ...]:
    origin = _field(fact, "origin")
    locus = _field(fact, "locus")
    observed_at = _field(fact, "observed_at") or _field(fact, "captured_at")
    if origin is None:
        return ()
    if isinstance(origin, str):
        source = origin if ":" in origin else f"source:{origin}"
        metadata = {}
    else:
        source = "origin:" + content_id(origin).split(":", 1)[1]
        metadata = {"origin": origin}
    return (
        Evidence(
            source,
            locator=None if locus is None else str(locus),
            retrieved_at=None if observed_at is None else str(observed_at),
            metadata=metadata,
        ),
    )


def state_from_semantic_facts(
    facts: Iterable[Any],
    *,
    conflict: str = "error",
    default_modality: str = OBSERVED,
) -> State:
    """Convert Metaformat-like semantic facts into an Asterisk state.

    This is duck-typed deliberately: the adapter works with Metaformat objects,
    plain dictionaries, or any object exposing similarly named attributes.
    """
    assertions = []
    for fact in facts:
        subject = _field(fact, "subject")
        concept = _field(fact, "concept")
        locus = _field(fact, "locus")
        if subject is None:
            if locus is None:
                raise ValueError("Semantic fact needs either subject or locus")
            subject = "locus:" + content_id(str(locus)).split(":", 1)[1]
        if not concept:
            raise ValueError("Semantic fact concept cannot be empty")
        metadata = {
            key: value
            for key, value in {
                "raw_value": _field(fact, "raw_value"),
                "observed_at": _field(fact, "observed_at"),
                "captured_at": _field(fact, "captured_at"),
                "affords": _field(fact, "affords"),
                "authority_ref": _field(fact, "authority_ref"),
                "derivation": _field(fact, "derivation"),
            }.items()
            if value is not None
        }
        assertions.append(
            Assertion(
                subject,
                concept,
                _field(fact, "value"),
                unit=_field(fact, "unit"),
                modality=_field(fact, "modality") or default_modality,
                evidence=_origin_evidence(fact),
                metadata=metadata,
            )
        )
    return State(assertions, conflict=conflict)


def semantic_records_from_state(state: State) -> list[dict[str, Any]]:
    """Export assertions in a Metaformat-compatible semantic-fact shape."""
    records = []
    for assertion in state:
        evidence = assertion.evidence[0] if assertion.evidence else None
        records.append(
            {
                "subject": str(assertion.subject),
                "concept": str(assertion.predicate),
                "raw_value": thaw_json(assertion.value),
                "value": thaw_json(assertion.value),
                "unit": None if assertion.unit is None else str(assertion.unit),
                "origin": None if evidence is None else str(evidence.source),
                "modality": assertion.modality,
                "observed_at": None if evidence is None else evidence.retrieved_at,
                "locus": None if evidence is None else evidence.locator,
                "derivation": assertion.metadata.to_dict(),
            }
        )
    return records
