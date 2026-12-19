"""Composable concept-provider interfaces."""

from __future__ import annotations

from collections.abc import Iterable, MutableMapping
from typing import Protocol, runtime_checkable

from .concepts import Concept
from .data import Identifier, concept_identifier


class ProviderError(RuntimeError):
    """A provider could not complete a concept operation."""


class ConceptNotFound(ProviderError, KeyError):
    """No concept is available for the requested identifier."""


@runtime_checkable
class ConceptProvider(Protocol):
    def get(self, identifier: Identifier | str) -> Concept:
        """Resolve one concept or raise :class:`ConceptNotFound`."""


class StaticConceptProvider:
    """An offline provider backed by explicit concepts."""

    def __init__(self, concepts: Iterable[Concept] = ()) -> None:
        self._concepts: dict[str, Concept] = {}
        for concept in concepts:
            self.register(concept)

    def register(self, concept: Concept) -> None:
        if not isinstance(concept, Concept):
            raise TypeError("StaticConceptProvider accepts Concept objects")
        self._concepts[str(concept.identifier)] = concept

    def get(self, identifier: Identifier | str) -> Concept:
        key = str(concept_identifier(identifier))
        try:
            return self._concepts[key]
        except KeyError as exc:
            raise ConceptNotFound(key) from exc

    def __contains__(self, identifier: Identifier | str) -> bool:
        return str(concept_identifier(identifier)) in self._concepts


class CompositeConceptProvider:
    """Try providers in order without coupling callers to their origin."""

    def __init__(self, providers: Iterable[ConceptProvider]) -> None:
        self.providers = tuple(providers)
        if not self.providers:
            raise ValueError("CompositeConceptProvider requires at least one provider")

    def get(self, identifier: Identifier | str) -> Concept:
        failures: list[str] = []
        for provider in self.providers:
            try:
                return provider.get(identifier)
            except ConceptNotFound as exc:
                failures.append(str(exc))
        normalized = str(concept_identifier(identifier))
        detail = "; ".join(failures)
        raise ConceptNotFound(f"{normalized} was not found in any provider: {detail}")


class CachingConceptProvider:
    """A provider decorator with caller-supplied mutable storage."""

    def __init__(
        self,
        provider: ConceptProvider,
        cache: MutableMapping[str, Concept] | None = None,
    ) -> None:
        self.provider = provider
        self.cache = {} if cache is None else cache

    def get(self, identifier: Identifier | str) -> Concept:
        key = str(concept_identifier(identifier))
        if key not in self.cache:
            self.cache[key] = self.provider.get(identifier)
        return self.cache[key]
