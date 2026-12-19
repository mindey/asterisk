from __future__ import annotations

from asterisk import Concept
from asterisk.actions import Action, Effect
from asterisk.goals import Between, Criterion, Goal
from asterisk.serialization import dumps, loads
from asterisk.state import Assertion, State


def test_model_objects_roundtrip_through_json() -> None:
    concept = Concept("schema:room", labels={"en": "room"})
    entity = concept.fact({"name": "office"}, identifier="room:office")
    state = State.from_entities([entity]).with_assertion(
        Assertion("room:office", "schema:temperature", 18, unit="ucum:Cel")
    )
    goal = Goal(
        [
            Criterion(
                "room:office",
                "schema:temperature",
                Between(20, 22),
                unit="ucum:Cel",
            )
        ],
        identifier="goal:comfort",
    )
    action = Action.deterministic(
        "heat",
        [Effect.set("room:office", "schema:temperature", 21, unit="ucum:Cel")],
        identifier="action:heat",
    )

    for value in (concept, entity, state, goal, action):
        restored = loads(dumps(value))
        assert type(restored) is type(value)
        assert restored.to_dict() == value.to_dict()
