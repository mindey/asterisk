from __future__ import annotations

import pytest

from asterisk import Concept, Evidence, Instance, get_lang
from asterisk.concepts import DESIRED, HYPOTHETICAL, OBSERVED


def test_local_concept_identity_is_content_addressed() -> None:
    left = Concept({"en": "dog", "lt": "šuo"})
    right = Concept({"lt": "šuo", "en": "dog"})
    assert left.identifier == right.identifier
    assert left.identifier.namespace == "local"


def test_bare_wikidata_identifier_is_namespaced_without_network() -> None:
    dog = Concept("Q144", labels={"en": "dog"})
    assert str(dog.identifier) == "wd:Q144"
    assert dog.label(["lt", "en"]) == "dog"


def test_concept_is_callable_and_preserves_old_fact_notation() -> None:
    dog = Concept({"en": "dog", "zh": "狗"})
    hypothesis = dog({"name": "Tako"})
    fact = dog({"name": "Tako"}, fact=True, identifier="animal:tako")
    goal = dog.goal({"name": "future companion"})

    assert hypothesis.modality == HYPOTHETICAL
    assert fact.modality == OBSERVED
    assert goal.modality == DESIRED
    assert fact.name == "Tako"
    assert fact.fact is True
    assert hypothesis.fact is False
    assert fact.details == {"name": "Tako"}
    assert fact.aliases["en"][0]["value"] == "dog"
    assert str(fact.subject) == "animal:tako"
    assert repr(hypothesis) == "*dog ({'name': 'Tako'})"
    assert repr(fact) == ".dog ({'name': 'Tako'})"


def test_fact_and_modality_cannot_conflict() -> None:
    dog = Concept({"en": "dog"})
    with pytest.raises(ValueError):
        dog({}, fact=True, modality=DESIRED)


def test_concept_properties_and_roundtrip() -> None:
    evidence = Evidence(
        "wd:Q144",
        locator="https://www.wikidata.org/wiki/Q144",
        metadata={"revision": 123},
    )
    dog = Concept(
        "Q144",
        labels={"en": "dog"},
        properties={"wd:P31": ["wd:Q55983715"]},
        evidence=[evidence],
    )
    assert dog.P31 == ("wd:Q55983715",)
    restored = Concept.from_dict(dog.to_dict())
    assert restored == dog


def test_language_compatibility_and_instance_helpers() -> None:
    assert get_lang({"lt": "meilė", "en": "love"}) == "love"
    instance = Instance("concept:thing", {"name": "x"})
    assert instance.name == "x"
