# Asterisk

Asterisk is a small, inspectable decision-modeling kernel. It represents:

```text
concepts → entities → attributable state
                        + explicit goal
                        + possible actions and outcomes
                        → comparable losses and risks
```

The core is offline, provider-neutral, deterministic, JSON-serializable, and has
no runtime dependencies. Wikidata is available as an explicit provider rather
than an implicit global ontology.

This is an alpha redesign of the historical `asterisk` package. The original
idea—compute risk with respect to goals over arbitrary assets—remains, but the
accidental Python-2-era dynamic-class architecture does not.

## Installation

```console
pip install asterisk
```

For the current development branch:

```console
pip install git+https://github.com/mindey/asterisk.git@refactor/general-decision-kernel
```

## A complete decision

```python
from asterisk import (
    Action,
    Assertion,
    Between,
    Criterion,
    DecisionProblem,
    Effect,
    Equals,
    Goal,
    State,
)

current = State(
    [
        Assertion("room:office", "schema:temperature", 18, unit="ucum:Cel"),
        Assertion("room:office", "schema:heater-ready", True),
    ]
)

goal = Goal(
    [
        Criterion(
            "room:office",
            "schema:temperature",
            Between(20, 22, scale=2),
            unit="ucum:Cel",
        )
    ],
    identifier="goal:comfort",
)

heat = Action.deterministic(
    "heat room",
    [Effect.set("room:office", "schema:temperature", 21, unit="ucum:Cel")],
    preconditions=[Criterion("room:office", "schema:heater-ready", Equals(True))],
)
wait = Action.deterministic("wait")

ranked = DecisionProblem(current, goal, [wait, heat]).rank()
assert ranked[0].action == heat
assert ranked[0].expected_loss == 0
```

Asterisk does not hide a preferred optimizer behind this operation. Every
criterion, normalization scale, outcome probability, expected loss, worst-case
loss, and variance remains inspectable.

## Model

### Identifiers

Every subject, predicate, concept, goal, action, unit, and source may use a
compact namespaced identifier:

```python
from asterisk import Identifier

Identifier.parse("wd:Q144")
Identifier.parse("office", default_namespace="room")
```

Bare Wikidata IDs such as `Q144` are normalized to `wd:Q144`. Other bare
concept IDs use the `concept:` namespace. The package does not require a
central identifier registry.

### Concepts and entities

A concept contains provider-neutral labels, descriptions, aliases, properties,
and evidence. Calling it creates an entity:

```python
from asterisk import Concept

Dog = Concept({"en": "dog", "lt": "šuo", "ja": "犬"})

tako = Dog.fact(
    {"name": "Tako", "legs": 4},
    identifier="animal:tako",
)
future_companion = Dog.goal({"temperament": "gentle"})
```

Local concepts receive content-derived identifiers. Explicit identifiers can
come from any vocabulary:

```python
Temperature = Concept(
    "schema:temperature",
    labels={"en": "temperature", "lt": "temperatūra"},
)
```

Historical convenience remains available:

```python
Dog = Concept({"en": "dog"})
hypothesis = Dog({"name": "Tako"})
fact = Dog({"name": "Tako"}, fact=True)

assert hypothesis.sign == "*"
assert fact.sign == "."
assert fact.details == {"name": "Tako"}
```

The explicit modalities are preferable: `observed`, `hypothetical`, `desired`,
`predicted`, and `planned`. Custom modality strings are allowed.

### States

A `State` holds at most one effective `Assertion` per
`(subject, predicate)` coordinate. Conflicts are errors unless the caller
explicitly selects `first` or `last` resolution.

```python
from asterisk import Assertion, State

before = State([Assertion("account:cash", "finance:balance", 100, unit="iso4217:EUR")])
after = State([Assertion("account:cash", "finance:balance", 125, unit="iso4217:EUR")])

change = before.diff(after).modified[0]
assert change.numeric_delta == 25
```

Assertions retain modality, confidence, evidence, units, and open metadata.
States are immutable and content-addressable.

### Goals

A goal is a vector of explicit criteria. Included target types are:

- `Equals`
- `OneOf`
- `AtLeast`
- `AtMost`
- `Between`
- `CloseTo`

Numeric target loss is dimensionless because every criterion exposes its scale.
Categorical equality uses loss `0` or `1`. Missing assertions and unit mismatch
are visible in each criterion result.

```python
assessment = goal.evaluate(current)

assessment.loss  # weighted mean criterion loss; lower is better
assessment.coverage  # fraction of criterion weight represented in the state
assessment.satisfied  # all criteria satisfied
assessment.criteria  # complete per-criterion diagnostics
```

`assessment.utility` is merely the monotonic convenience transform
`1 / (1 + loss)`; Asterisk treats the explicit loss vector as primary.

### Actions and uncertainty

An action has preconditions and one or more discrete outcomes. Probabilities
must sum to one.

```python
from asterisk import Action, Effect, Outcome

uncertain_heater = Action(
    "uncertain heater",
    [
        Outcome(
            0.8,
            [Effect.set("room:office", "schema:temperature", 21, unit="ucum:Cel")],
            label="works",
        ),
        Outcome(
            0.2,
            [Effect.set("room:office", "schema:temperature", 10, unit="ucum:Cel")],
            label="fails badly",
        ),
    ],
)

result = uncertain_heater.assess(current, goal)
result.expected_loss
result.best_loss
result.worst_loss
result.loss_variance
result.risk  # worst_loss - expected_loss
```

Effects currently support `set`, numeric `add`, and `remove`. Costs are not a
special hidden field: represent money, time, energy, social cost, or any other
resource as ordinary state predicates and include the corresponding criteria in
the goal.

### Plans

A `Plan` sequences actions and preserves every resulting scenario:

```python
from asterisk import Plan

plan = Plan("prepare room", [inspect_heater, uncertain_heater, verify_temperature])
scenarios = plan.simulate(current, max_scenarios=1000)
assessment = plan.assess(current, goal)
```

Outcome probabilities multiply across steps, and each scenario retains its full
action/outcome trace. `max_scenarios` is a hard explicit guard against silent
combinatorial explosion. Asterisk does not merge paths merely because they end
in equal states; callers may do so when trace identity is irrelevant.

## Concept providers

Concept construction never performs network I/O. Providers are explicit and
composable.

```python
from asterisk import (
    CompositeConceptProvider,
    Concept,
    StaticConceptProvider,
    WikidataProvider,
)

local = StaticConceptProvider([Concept("org:trusted-vendor", labels={"en": "trusted vendor"})])
remote = WikidataProvider(languages=["en", "lt"], include_claims=True)
provider = CompositeConceptProvider([local, remote])

dog = provider.get("Q144")
```

`WikidataProvider` supports injected transports and mutable caches, making it
testable and usable with custom HTTP, persistence, or rate-limiting layers. Its
core output is still an ordinary `Concept`; decision code does not depend on
Wikidata.

## Serialization

All public model objects are deterministic JSON data:

```python
from asterisk import dumps, loads

encoded = dumps(goal, indent=2)
restored = loads(encoded)
assert restored.to_dict() == goal.to_dict()
```

Values are intentionally limited to deterministic JSON-compatible structures.
NaN, infinity, sets, arbitrary Python objects, and implicit executable callables
are rejected. Encode domain objects explicitly before placing them in a state.

## Metaformat interoperability

Asterisk models decisions; Metaformat models attributable interpretation of
heterogeneous records. They meet at semantic facts:

```python
from asterisk import semantic_records_from_state, state_from_semantic_facts

state = state_from_semantic_facts(metaformat_facts)
records = semantic_records_from_state(state)
```

The adapter is duck-typed and has no hard dependency on Metaformat. It preserves
coordinates, normalized values, units, modalities, origins, observation times,
loci, and derivation metadata.

## What Asterisk does not assume

Asterisk does not assume that:

- Wikidata is the only ontology;
- every goal can be reduced to money;
- every uncertainty is Gaussian;
- one scalar utility function is objectively correct;
- a hidden optimizer should choose on the caller's behalf;
- current observations, predictions, desires, and plans are the same modality;
- arbitrary Python execution is an acceptable serialization format.

It supplies a small common substrate on which domain-specific estimators,
optimizers, causal models, simulations, planners, and interfaces can operate.

## Status

`0.1.0a1` is an alpha redesign. See `MIGRATION.md` for changes from `0.0.8` and
`docs/2026-12-19_general-decision-kernel.md` for the model rationale.

## License

MIT.
