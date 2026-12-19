"""Provider-neutral concepts, entities, modalities, and provenance."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .data import (
    FrozenMap,
    Identifier,
    concept_identifier,
    content_id,
    thaw_json,
)

OBSERVED = "observed"
HYPOTHETICAL = "hypothetical"
DESIRED = "desired"
PREDICTED = "predicted"
PLANNED = "planned"

_MODALITY_SIGNS = {
    OBSERVED: ".",
    HYPOTHETICAL: "*",
    DESIRED: "*",
    PREDICTED: "~",
    PLANNED: ">",
}


def _confidence(value: float | None) -> float | None:
    if value is None:
        return None
    result = float(value)
    if not 0.0 <= result <= 1.0:
        raise ValueError("Confidence must be between 0 and 1")
    return result


def _language_map(value: dict[str, str] | FrozenMap | None) -> FrozenMap:
    result = FrozenMap(value or {})
    for language, text in result.items():
        if not language or not isinstance(text, str) or not text:
            raise ValueError("Language maps require non-empty language and text strings")
    return result


def _alias_map(value: dict[str, list[str] | tuple[str, ...]] | FrozenMap | None) -> FrozenMap:
    result = FrozenMap(value or {})
    for language, aliases in result.items():
        if not language or not isinstance(aliases, tuple):
            raise ValueError("Aliases must map language codes to sequences of strings")
        if any(not isinstance(alias, str) or not alias for alias in aliases):
            raise ValueError("Aliases must be non-empty strings")
    return result


@dataclass(frozen=True, init=False)
class Evidence:
    """A minimal provenance pointer retained with concepts and assertions."""

    source: Identifier
    locator: str | None
    retrieved_at: str | None
    metadata: FrozenMap

    def __init__(
        self,
        source: Identifier | str,
        *,
        locator: str | None = None,
        retrieved_at: str | None = None,
        metadata: dict[str, Any] | FrozenMap | None = None,
    ) -> None:
        object.__setattr__(self, "source", Identifier.parse(source, default_namespace="source"))
        object.__setattr__(self, "locator", locator)
        object.__setattr__(self, "retrieved_at", retrieved_at)
        object.__setattr__(self, "metadata", FrozenMap(metadata or {}))

    def to_dict(self) -> dict[str, Any]:
        return {
            "source": str(self.source),
            "locator": self.locator,
            "retrieved_at": self.retrieved_at,
            "metadata": self.metadata.to_dict(),
        }

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> Evidence:
        return cls(
            value["source"],
            locator=value.get("locator"),
            retrieved_at=value.get("retrieved_at"),
            metadata=value.get("metadata"),
        )


@dataclass(frozen=True, init=False)
class Concept:
    """A namespaced concept independent of any particular ontology provider.

    A concept is callable for continuity with the historical Asterisk API; the
    call creates an :class:`Entity` rather than dynamically creating a class.
    """

    identifier: Identifier
    labels: FrozenMap
    descriptions: FrozenMap
    aliases: FrozenMap
    properties: FrozenMap
    evidence: tuple[Evidence, ...]

    def __init__(
        self,
        identifier: Identifier | str | dict[str, str],
        *,
        labels: dict[str, str] | FrozenMap | None = None,
        descriptions: dict[str, str] | FrozenMap | None = None,
        aliases: dict[str, list[str] | tuple[str, ...]] | FrozenMap | None = None,
        properties: dict[str, Any] | FrozenMap | None = None,
        evidence: tuple[Evidence, ...] | list[Evidence] = (),
    ) -> None:
        if isinstance(identifier, dict):
            if labels is not None:
                raise TypeError("Pass either a labels mapping or identifier + labels, not both")
            labels = identifier
            identity_payload = {
                "labels": labels,
                "descriptions": descriptions or {},
                "aliases": aliases or {},
                "properties": properties or {},
            }
            normalized_identifier = Identifier(
                "local", content_id(identity_payload).split(":", 1)[1]
            )
        else:
            normalized_identifier = concept_identifier(identifier)

        object.__setattr__(self, "identifier", normalized_identifier)
        object.__setattr__(self, "labels", _language_map(labels))
        object.__setattr__(self, "descriptions", _language_map(descriptions))
        object.__setattr__(self, "aliases", _alias_map(aliases))
        object.__setattr__(self, "properties", FrozenMap(properties or {}))
        object.__setattr__(self, "evidence", tuple(evidence))

    def label(self, languages: tuple[str, ...] | list[str] = ("en",)) -> str:
        """Choose a label by language preference, then deterministic fallback."""
        for language in languages:
            if language in self.labels:
                return self.labels[language]
            base = language.split("-", 1)[0]
            if base in self.labels:
                return self.labels[base]
        if self.labels:
            return self.labels[sorted(self.labels)[0]]
        for language in sorted(self.aliases):
            aliases = self.aliases[language]
            if aliases:
                return aliases[0]
        return str(self.identifier)

    def property(self, identifier: Identifier | str, default: Any = None) -> Any:
        key = str(concept_identifier(identifier))
        return self.properties.get(key, default)

    def __getattr__(self, name: str) -> Any:
        if name in self.properties:
            return self.properties[name]
        wikidata_key = f"wd:{name}"
        if wikidata_key in self.properties:
            return self.properties[wikidata_key]
        raise AttributeError(name)

    def __call__(
        self,
        attributes: dict[str, Any] | FrozenMap | None = None,
        *,
        identifier: Identifier | str | None = None,
        modality: str | None = None,
        fact: bool | None = None,
        confidence: float | None = None,
        evidence: tuple[Evidence, ...] | list[Evidence] = (),
    ) -> Entity:
        if modality is not None and fact is not None:
            expected = OBSERVED if fact else HYPOTHETICAL
            if modality != expected:
                raise ValueError("fact and modality specify conflicting meanings")
        selected = modality or (OBSERVED if fact else HYPOTHETICAL)
        return Entity(
            concept=self,
            attributes=attributes or {},
            identifier=identifier,
            modality=selected,
            confidence=confidence,
            evidence=evidence,
        )

    def fact(self, attributes: dict[str, Any] | None = None, **kwargs: Any) -> Entity:
        return self(attributes, modality=OBSERVED, **kwargs)

    def goal(self, attributes: dict[str, Any] | None = None, **kwargs: Any) -> Entity:
        return self(attributes, modality=DESIRED, **kwargs)

    def hypothesis(self, attributes: dict[str, Any] | None = None, **kwargs: Any) -> Entity:
        return self(attributes, modality=HYPOTHETICAL, **kwargs)

    def predicted(self, attributes: dict[str, Any] | None = None, **kwargs: Any) -> Entity:
        return self(attributes, modality=PREDICTED, **kwargs)

    def to_dict(self) -> dict[str, Any]:
        return {
            "$type": "concept",
            "identifier": str(self.identifier),
            "labels": self.labels.to_dict(),
            "descriptions": self.descriptions.to_dict(),
            "aliases": self.aliases.to_dict(),
            "properties": self.properties.to_dict(),
            "evidence": [item.to_dict() for item in self.evidence],
        }

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> Concept:
        return cls(
            value["identifier"],
            labels=value.get("labels"),
            descriptions=value.get("descriptions"),
            aliases=value.get("aliases"),
            properties=value.get("properties"),
            evidence=[Evidence.from_dict(item) for item in value.get("evidence", [])],
        )

    def __repr__(self) -> str:
        return f"Concept({str(self.identifier)!r}, label={self.label()!r})"


@dataclass(frozen=True, init=False)
class Entity:
    """An identified or anonymous instance of a concept in a stated modality."""

    concept: Concept
    attributes: FrozenMap
    identifier: Identifier | None
    modality: str
    confidence: float | None
    evidence: tuple[Evidence, ...]

    def __init__(
        self,
        *,
        concept: Concept,
        attributes: dict[str, Any] | FrozenMap | None = None,
        identifier: Identifier | str | None = None,
        modality: str = HYPOTHETICAL,
        confidence: float | None = None,
        evidence: tuple[Evidence, ...] | list[Evidence] = (),
    ) -> None:
        if not isinstance(concept, Concept):
            raise TypeError("Entity concept must be a Concept")
        if not modality or modality.strip() != modality:
            raise ValueError("Modality must be a non-empty normalized string")
        object.__setattr__(self, "concept", concept)
        object.__setattr__(self, "attributes", FrozenMap(attributes or {}))
        object.__setattr__(
            self,
            "identifier",
            None
            if identifier is None
            else Identifier.parse(identifier, default_namespace="entity"),
        )
        object.__setattr__(self, "modality", modality)
        object.__setattr__(self, "confidence", _confidence(confidence))
        object.__setattr__(self, "evidence", tuple(evidence))

    @property
    def subject(self) -> Identifier:
        if self.identifier is not None:
            return self.identifier
        payload = {
            "concept": str(self.concept.identifier),
            "attributes": self.attributes.to_dict(),
            "modality": self.modality,
        }
        return Identifier("anon", content_id(payload).split(":", 1)[1])

    @property
    def sign(self) -> str:
        return _MODALITY_SIGNS.get(self.modality, "?")

    @property
    def fact(self) -> bool:
        """Historical compatibility: observed entities are facts."""
        return self.modality == OBSERVED

    @property
    def details(self) -> dict[str, Any]:
        """Historical compatibility alias for ``attributes``."""
        return self.attributes.to_dict()

    @property
    def alias(self) -> str:
        return self.label()

    @property
    def aliases(self) -> dict[str, list[dict[str, str]]]:
        """Historical Wikidata-like alias shape, synthesized from concept text."""
        result: dict[str, list[dict[str, str]]] = {}
        languages = set(self.concept.labels) | set(self.concept.aliases)
        for language in sorted(languages):
            values: list[str] = []
            label = self.concept.labels.get(language)
            if label:
                values.append(label)
            values.extend(
                alias for alias in self.concept.aliases.get(language, ()) if alias not in values
            )
            result[language] = [{"language": language, "value": value} for value in values]
        return result

    @property
    def claims(self) -> dict[str, Any]:
        return self.concept.properties.to_dict()

    @property
    def languages(self) -> tuple[str, ...]:
        return tuple(sorted(set(self.concept.labels) | set(self.concept.aliases)))

    def label(self, languages: tuple[str, ...] | list[str] = ("en",)) -> str:
        return self.concept.label(languages)

    def __getattr__(self, name: str) -> Any:
        if name in self.attributes:
            return self.attributes[name]
        raise AttributeError(name)

    def to_dict(self) -> dict[str, Any]:
        return {
            "$type": "entity",
            "concept": self.concept.to_dict(),
            "attributes": self.attributes.to_dict(),
            "identifier": None if self.identifier is None else str(self.identifier),
            "modality": self.modality,
            "confidence": self.confidence,
            "evidence": [item.to_dict() for item in self.evidence],
        }

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> Entity:
        return cls(
            concept=Concept.from_dict(value["concept"]),
            attributes=value.get("attributes"),
            identifier=value.get("identifier"),
            modality=value.get("modality", HYPOTHETICAL),
            confidence=value.get("confidence"),
            evidence=[Evidence.from_dict(item) for item in value.get("evidence", [])],
        )

    def __repr__(self) -> str:
        details = self.attributes.to_dict()
        suffix = f" ({details!r})" if details else ""
        return f"{self.sign}{self.label()}{suffix}"


def get_lang(
    values: dict[str, Any] | FrozenMap,
    languages: tuple[str, ...] | list[str] = ("en", "zh", "de", "ru", "fr"),
) -> Any:
    """Compatibility helper: select a language value with stable fallback."""
    mapping = FrozenMap(values)
    for language in languages:
        if language in mapping:
            return thaw_json(mapping[language])
    if not mapping:
        raise KeyError("No language values are available")
    return thaw_json(mapping[sorted(mapping)[0]])


def Instance(identifier: Identifier | str, attributes: dict[str, Any] | None = None) -> Entity:
    """Compatibility helper returning an anonymous concept instance."""
    return Concept(identifier)(attributes or {})
