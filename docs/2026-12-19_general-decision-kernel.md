# General Decision Kernel

## Why the original abstraction almost worked

The 2016 Asterisk notes contained four durable insights:

1. arbitrary things can be treated as assets;
2. goals are descriptions of possible states, not a separate ontological kind;
3. actions transform collections of assets and qualities;
4. risk exists only relative to a goal and uncertain outcomes.

The original implementation coupled these ideas to dynamic Python classes,
implicit Wikidata requests, and an unfinished `F/X/Y/Process` skeleton. The
redesign keeps the insights while separating their orthogonal dimensions.

## Orthogonal dimensions

### Identity

Everything addressable has a namespaced identifier. No global ontology is
required. `wd:Q144`, `schema:temperature`, `room:office`, and local
content-derived identifiers can coexist.

### Meaning

A `Concept` carries multilingual text, open properties, and provenance. It does
not determine storage, network access, or optimization semantics.

### Instantiation

An `Entity` says that a concept is instantiated with attributes under a
modality. Observed, hypothetical, desired, predicted, and planned entities are
not conflated.

### State

An `Assertion` binds a subject and predicate to a value, unit, modality,
confidence, and evidence. A `State` is an immutable effective map over those
coordinates.

### Goal

A `Goal` is a vector of explicit `Criterion` objects. Every criterion defines
its target, weight, missing-value behavior, unit expectation, and normalization
scale. The package does not smuggle an interpersonal utility theory into a
single opaque score.

### Transition

An `Action` has preconditions and one or more probabilistic `Outcome` objects.
Each outcome is a sequence of explicit state effects.

### Plan

A `Plan` is an ordered action sequence. Discrete uncertainty branches explicitly,
probabilities multiply across steps, and every final scenario retains its trace.
A caller-supplied branch limit prevents hidden exponential work.

### Risk

For one goal, every outcome or final plan scenario produces a loss. Asterisk reports the entire set and
simple transparent summaries:

- expected loss;
- best and worst loss;
- loss variance and standard deviation;
- downside spread (`worst - expected`).

Domain-specific risk measures—CVaR, entropic risk, lexicographic constraints,
robust optimization, stochastic dominance—can be layered above this data
without changing the core.

## Why values are deterministic JSON

Opaque Python objects and executable callables make content addressing,
interchange, provenance, caching, and cross-language use unreliable. The core
therefore accepts only finite JSON-like values. Specialized models should be
serialized by their owning domain before entering a state.

This restriction creates useful pressure: meaning that matters to a decision
must become inspectable data rather than hidden process memory.

## Why network access is outside Concept

A concept reference and a concept lookup are different operations. Making
`Concept("Q144")` perform HTTP conflates identity with retrieval and causes:

- nondeterministic construction;
- fragile offline use;
- network-dependent tests;
- hidden latency and authority;
- inability to substitute another ontology or cache.

`ConceptProvider` makes retrieval explicit and composable. Wikidata is one
provider among local registries, organizational vocabularies, generated schemas,
and future semantic stores.

## Relationship to Metaformat

Metaformat asks:

> How does heterogeneous source material become attributable semantic facts?

Asterisk asks:

> Given attributable facts, goals, and possible transitions, how do alternatives
> compare?

The shared boundary is a fact with subject, concept/predicate, value, unit,
modality, source, observation time, and derivation. Neither package should absorb
the other.

## Relationship to StepIO and PlanDF

StepIO expressions can become parsers for action effects and resource predicates.
PlanDF can become an estimator or simulator producing Asterisk outcome
distributions. Neither needs to define concept identity, state conflict,
provenance, or goal semantics independently.

A future adapter might map:

```text
StepIO input/output quantities → Action effects
PlanDF scenarios              → Outcome probabilities and effects
Asterisk Goal                 → scenario loss evaluation
```

## Generalization boundary

The core should remain small. It should not directly contain:

- HTTP clients other than optional providers;
- database sessions;
- process schedulers;
- model training loops;
- arbitrary unit conversion;
- causal discovery;
- plan search algorithms;
- actuator execution;
- authority or permission decisions.

Those belong in adapters and agents. Asterisk's job is to preserve the semantic
shape needed for them to coordinate without silently changing the decision.
