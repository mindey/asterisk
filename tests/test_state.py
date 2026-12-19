from __future__ import annotations

import pytest

from asterisk import Concept
from asterisk.state import Assertion, State, StateConflict


def test_state_is_coordinate_indexed_and_immutable() -> None:
    temperature = Assertion("room:office", "schema:temperature", 18.0, unit="ucum:Cel")
    state = State([temperature])
    assert state.value("room:office", "schema:temperature") == 18.0
    assert state.assertion("room:office", "schema:temperature") == temperature

    warmer = state.with_assertion(
        Assertion("room:office", "schema:temperature", 21.0, unit="ucum:Cel")
    )
    assert state.value("room:office", "schema:temperature") == 18.0
    assert warmer.value("room:office", "schema:temperature") == 21.0


def test_conflicts_are_explicit() -> None:
    one = Assertion("x:1", "p:value", 1)
    two = Assertion("x:1", "p:value", 2)
    with pytest.raises(StateConflict):
        State([one, two])
    assert State([one, two], conflict="last").value("x:1", "p:value") == 2


def test_entities_flatten_to_assertions() -> None:
    dog = Concept({"en": "dog"})
    tako = dog.fact({"name": "Tako", "legs": 4}, identifier="animal:tako")
    state = State.from_entities([tako])
    assert state.value("animal:tako", "rdf:type") == str(dog.identifier)
    assert state.value("animal:tako", "name") == "Tako"
    assert state.value("animal:tako", "legs") == 4


def test_state_diff_reports_numeric_change() -> None:
    before = State([Assertion("account:cash", "finance:balance", 100, unit="iso4217:EUR")])
    after = State([Assertion("account:cash", "finance:balance", 125, unit="iso4217:EUR")])
    delta = before.diff(after)
    assert len(delta.modified) == 1
    assert delta.modified[0].numeric_delta == 25.0
    assert before.content_id() != after.content_id()


def test_state_roundtrip_is_stable() -> None:
    state = State(
        [
            Assertion(
                "room:office",
                "schema:temperature",
                21.0,
                unit="ucum:Cel",
                metadata={"sensor": "a"},
            )
        ]
    )
    assert State.from_dict(state.to_dict()) == state
