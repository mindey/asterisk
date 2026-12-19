"""Deterministic JSON serialization for Asterisk's public data model."""

from __future__ import annotations

import json
from typing import Any

from .actions import Action, Plan
from .concepts import Concept, Entity, Evidence
from .data import FrozenMap, Identifier, freeze_json, thaw_json
from .goals import Goal
from .state import Assertion, State


def to_data(value: Any) -> Any:
    """Convert a supported model object into plain JSON-compatible data."""
    if isinstance(value, Identifier):
        return {"$type": "identifier", "value": str(value)}
    if isinstance(value, FrozenMap):
        return value.to_dict()
    if isinstance(value, Evidence):
        return {"$type": "evidence", **value.to_dict()}
    if isinstance(value, (Concept, Entity, Assertion, State, Goal, Action, Plan)):
        return value.to_dict()
    if isinstance(value, dict):
        return {str(key): to_data(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [to_data(item) for item in value]
    return thaw_json(freeze_json(value))


def from_data(value: Any) -> Any:
    """Reconstruct supported model objects from :func:`to_data` output."""
    if isinstance(value, list):
        return [from_data(item) for item in value]
    if not isinstance(value, dict):
        return value

    kind = value.get("$type")
    if kind == "identifier":
        return Identifier.parse(value["value"])
    if kind == "evidence":
        return Evidence.from_dict({key: item for key, item in value.items() if key != "$type"})
    if kind == "concept":
        return Concept.from_dict(value)
    if kind == "entity":
        return Entity.from_dict(value)
    if kind == "assertion":
        return Assertion.from_dict(value)
    if kind == "state":
        return State.from_dict(value)
    if kind == "goal":
        return Goal.from_dict(value)
    if kind == "action":
        return Action.from_dict(value)
    if kind == "plan":
        return Plan.from_dict(value)
    return {key: from_data(item) for key, item in value.items()}


def dumps(value: Any, *, indent: int | None = None) -> str:
    """Serialize with stable key ordering and UTF-8 text preservation."""
    return json.dumps(
        to_data(value),
        sort_keys=True,
        separators=(",", ":") if indent is None else None,
        ensure_ascii=False,
        allow_nan=False,
        indent=indent,
    )


def loads(value: str) -> Any:
    """Deserialize one Asterisk model object or ordinary JSON value."""
    return from_data(json.loads(value))
