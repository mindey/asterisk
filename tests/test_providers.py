from __future__ import annotations

import pytest

from asterisk import Concept
from asterisk.providers import (
    CachingConceptProvider,
    CompositeConceptProvider,
    ConceptNotFound,
    StaticConceptProvider,
)
from asterisk.wikidata import WikidataProvider


def test_static_composite_and_caching_providers() -> None:
    dog = Concept("Q144", labels={"en": "dog"})
    static = StaticConceptProvider([dog])
    assert static.get("Q144") is dog
    with pytest.raises(ConceptNotFound):
        static.get("Q146")

    fallback = StaticConceptProvider([Concept("Q146", labels={"en": "cat"})])
    composite = CompositeConceptProvider([static, fallback])
    assert composite.get("Q146").label() == "cat"

    calls = []

    class CountingProvider:
        def get(self, identifier):
            calls.append(identifier)
            return dog

    cached = CachingConceptProvider(CountingProvider())
    assert cached.get("Q144") is dog
    assert cached.get("Q144") is dog
    assert len(calls) == 1


def wikidata_payload():
    return {
        "entities": {
            "Q144": {
                "id": "Q144",
                "lastrevid": 123,
                "modified": "2026-01-01T00:00:00Z",
                "labels": {
                    "en": {"language": "en", "value": "dog"},
                    "lt": {"language": "lt", "value": "šuo"},
                },
                "descriptions": {"en": {"language": "en", "value": "domesticated canine"}},
                "aliases": {
                    "en": [
                        {"language": "en", "value": "domestic dog"},
                        {"language": "en", "value": "Canis familiaris"},
                    ]
                },
                "claims": {
                    "P31": [
                        {
                            "mainsnak": {
                                "snaktype": "value",
                                "datavalue": {
                                    "type": "wikibase-entityid",
                                    "value": {"id": "Q55983715"},
                                },
                            }
                        }
                    ]
                },
            }
        }
    }


def test_wikidata_provider_is_injected_cached_and_normalized() -> None:
    calls = []

    def transport(url, params, timeout, headers):
        calls.append((url, params, timeout, headers))
        return wikidata_payload()

    provider = WikidataProvider(
        languages=["lt", "en"],
        include_claims=True,
        transport=transport,
    )
    dog = provider.get("Q144")
    assert dog.label(["lt"]) == "šuo"
    assert dog.descriptions["en"] == "domesticated canine"
    assert dog.P31 == ("wd:Q55983715",)
    assert dog.evidence[0].metadata["revision"] == 123
    assert provider.get("wd:Q144") is dog
    assert len(calls) == 1
    assert calls[0][1]["props"].endswith("|claims")


def test_wikidata_missing_and_search() -> None:
    def missing_transport(url, params, timeout, headers):
        if params["action"] == "wbsearchentities":
            return {
                "search": [
                    {
                        "id": "Q144",
                        "label": "dog",
                        "description": "domesticated canine",
                        "aliases": ["domestic dog"],
                    }
                ]
            }
        return {"entities": {"Q999": {"id": "Q999", "missing": ""}}}

    provider = WikidataProvider(transport=missing_transport)
    with pytest.raises(ConceptNotFound):
        provider.get("Q999")
    results = provider.search("dog")
    assert len(results) == 1
    assert results[0].identifier.value == "Q144"
    assert results[0].label() == "dog"
