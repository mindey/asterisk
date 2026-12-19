"""Deterministic JSON-like values and namespaced identifiers."""

from __future__ import annotations

import hashlib
import json
import math
import re
from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from typing import Any

_NAMESPACE = re.compile(r"^[A-Za-z][A-Za-z0-9._-]*$")


class DataError(ValueError):
    """A value cannot be represented by Asterisk's deterministic data model."""


class FrozenMap(Mapping[str, Any]):
    """A small immutable mapping with recursively frozen JSON-compatible values."""

    __slots__ = ("_dict", "_items")

    def __init__(self, value: Mapping[str, Any] | None = None) -> None:
        data = {} if value is None else value
        if not isinstance(data, Mapping):
            raise TypeError("FrozenMap expects a mapping")
        frozen: dict[str, Any] = {}
        for key, item in data.items():
            if not isinstance(key, str):
                raise DataError(f"JSON object keys must be strings, got {type(key).__name__}")
            frozen[key] = freeze_json(item)
        self._dict = frozen
        self._items = tuple(sorted(frozen.items()))

    def __getitem__(self, key: str) -> Any:
        return self._dict[key]

    def __iter__(self) -> Iterator[str]:
        return iter(self._dict)

    def __len__(self) -> int:
        return len(self._dict)

    def __repr__(self) -> str:
        return f"FrozenMap({self._dict!r})"

    def __hash__(self) -> int:
        return hash(self._items)

    def to_dict(self) -> dict[str, Any]:
        return {key: thaw_json(value) for key, value in self._dict.items()}


def freeze_json(value: Any) -> Any:
    """Recursively freeze a deterministic JSON-compatible value."""
    if isinstance(value, FrozenMap):
        return value
    if value is None or isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise DataError("NaN and infinity are not deterministic JSON values")
        return value
    if isinstance(value, Mapping):
        return FrozenMap(value)
    if isinstance(value, (list, tuple)):
        return tuple(freeze_json(item) for item in value)
    raise DataError(
        f"Unsupported value type {type(value).__name__}; encode it as JSON-compatible data"
    )


def thaw_json(value: Any) -> Any:
    """Convert recursively frozen data back to ordinary JSON-compatible values."""
    if isinstance(value, FrozenMap):
        return value.to_dict()
    if isinstance(value, tuple):
        return [thaw_json(item) for item in value]
    return value


def canonical_json(value: Any) -> str:
    """Encode a value deterministically for hashing and interchange."""
    return json.dumps(
        thaw_json(freeze_json(value)),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )


def content_id(value: Any, *, prefix: str = "sha256") -> str:
    """Return a content-addressed identifier for deterministic data."""
    digest = hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()
    return f"{prefix}:{digest}"


@dataclass(frozen=True, order=True)
class Identifier:
    """A compact namespaced identifier such as ``wd:Q144`` or ``room:office``."""

    namespace: str
    value: str

    def __post_init__(self) -> None:
        if not _NAMESPACE.fullmatch(self.namespace):
            raise ValueError(f"Invalid identifier namespace: {self.namespace!r}")
        if not self.value or self.value.strip() != self.value:
            raise ValueError("Identifier value must be non-empty and have no edge whitespace")

    @classmethod
    def parse(
        cls,
        value: Identifier | str,
        *,
        default_namespace: str = "local",
    ) -> Identifier:
        if isinstance(value, cls):
            return value
        if not isinstance(value, str):
            raise TypeError(f"Identifier must be text, got {type(value).__name__}")
        text = value.strip()
        if not text:
            raise ValueError("Identifier cannot be empty")
        if ":" in text:
            namespace, local = text.split(":", 1)
            return cls(namespace, local)
        return cls(default_namespace, text)

    def __str__(self) -> str:
        return f"{self.namespace}:{self.value}"


def concept_identifier(value: Identifier | str) -> Identifier:
    """Normalize a concept identifier, recognizing bare Wikidata IDs."""
    if isinstance(value, Identifier):
        return value
    if re.fullmatch(r"[QP]\d+", value.strip()):
        return Identifier("wd", value.strip())
    return Identifier.parse(value, default_namespace="concept")
