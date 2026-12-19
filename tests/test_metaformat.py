from __future__ import annotations

from dataclasses import dataclass

from asterisk.metaformat import semantic_records_from_state, state_from_semantic_facts


@dataclass
class Fact:
    subject: str
    concept: str
    raw_value: object
    value: object
    unit: str | None
    origin: str
    modality: str
    observed_at: str
    locus: str
    derivation: dict


def test_metaformat_adapter_preserves_coordinate_value_and_provenance() -> None:
    facts = [
        Fact(
            subject="room:office",
            concept="schema:temperature",
            raw_value="21",
            value=21,
            unit="ucum:Cel",
            origin="sensor:a",
            modality="observed",
            observed_at="2026-12-19T08:00:00Z",
            locus="ctx:/devices/0/temperature",
            derivation={"normalizer": "to:int"},
        )
    ]
    state = state_from_semantic_facts(facts)
    assertion = state.assertion("room:office", "schema:temperature")
    assert assertion is not None
    assert assertion.value == 21
    assert str(assertion.unit) == "ucum:Cel"
    assert str(assertion.evidence[0].source) == "sensor:a"
    assert assertion.metadata["raw_value"] == "21"

    records = semantic_records_from_state(state)
    assert records[0]["subject"] == "room:office"
    assert records[0]["concept"] == "schema:temperature"
    assert records[0]["origin"] == "sensor:a"
