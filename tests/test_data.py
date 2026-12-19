from __future__ import annotations

import pytest

from asterisk.data import DataError, FrozenMap, Identifier, canonical_json, content_id


def test_frozen_data_is_order_stable_and_immutable() -> None:
    left = FrozenMap({"b": [2, 3], "a": {"x": 1}})
    right = FrozenMap({"a": {"x": 1}, "b": [2, 3]})
    assert left == right
    assert hash(left) == hash(right)
    assert canonical_json(left) == '{"a":{"x":1},"b":[2,3]}'
    assert content_id(left) == content_id(right)
    assert left["b"] == (2, 3)


def test_non_json_values_and_non_finite_numbers_are_rejected() -> None:
    with pytest.raises(DataError):
        FrozenMap({"bad": object()})
    with pytest.raises(DataError):
        FrozenMap({"bad": float("nan")})


def test_identifiers_are_namespaced_and_parseable() -> None:
    assert str(Identifier.parse("room:office")) == "room:office"
    assert str(Identifier.parse("office", default_namespace="room")) == "room:office"
    with pytest.raises(ValueError):
        Identifier("not a namespace", "x")
