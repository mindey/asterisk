# Migrating from Asterisk 0.0.8

## Concepts remain callable

The most useful historical shape is preserved:

```python
Dog = Concept({"en": "dog"})
dog = Dog({"name": "Tako"})
fact = Dog({"name": "Tako"}, fact=True)
```

`Dog` is now a `Concept` data object rather than a dynamically generated Python
class. `dog` and `fact` are `Entity` objects.

Compatibility properties include:

- `entity.details`
- `entity.fact`
- `entity.sign`
- `entity.alias`
- `entity.aliases`
- `entity.claims`
- `entity.languages`

Use the explicit fields `attributes`, `modality`, `concept`, and `evidence` in
new code.

## Wikidata access is explicit

Old behavior:

```python
Dog = Concept("Q144")  # made an HTTP request
```

New behavior:

```python
Dog = Concept("Q144")  # offline reference only
Dog = WikidataProvider(languages=["en", "lt"]).get("Q144")
```

This removes network I/O from constructors, supports deterministic tests, and
allows non-Wikidata vocabularies.

## Claims are normalized

When `include_claims=True`, Wikidata claims become provider-neutral property
values keyed by namespaced property identifiers such as `wd:P31`. Entity IDs
become strings such as `wd:Q55983715`; quantities and times become explicit JSON
objects.

The complete original Wikidata statement object is not used as the core model.
Applications requiring qualifiers and references should retain the source
payload in their provider or extend the evidence metadata.

## Facts and goals are distinct modalities

Historical `fact=False` meant everything non-factual. New code should distinguish:

```python
concept.hypothesis(...)
concept.goal(...)
concept.predicted(...)
concept.fact(...)
```

The `fact=` argument remains for compatibility and maps `True` to `observed` and
`False` to `hypothetical`.

## F, X, Y, and Process

The old placeholders are replaced by concrete structures:

- `F` → `State`
- `Y` → `Goal`
- `X` → `Action`
- `Process` → `DecisionProblem`

```python
problem = DecisionProblem(state, goal, actions)
ranked = problem.rank()
```

No background collection or prediction loop is started by the package. External
agents remain responsible for observation, model fitting, action execution, and
authority boundaries.
