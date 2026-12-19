# Change Log

## [Unreleased]

## [0.1.0a1] - 2026-12-19

### Added

- Provider-neutral, namespaced concepts and callable concept instances.
- Explicit entity modalities: observed, hypothetical, desired, predicted, and
  planned, while retaining historical `fact=True` convenience.
- Immutable assertions and coordinate-indexed world states.
- State diffing with numeric deltas where units agree.
- Weighted goals with inspectable target losses, coverage, and diagnostics.
- Deterministic and probabilistic actions with preconditions and state effects.
- Sequential plans with probability propagation, traces, and branch limits.
- Expected, best-case, worst-case, variance, and downside-risk action metrics.
- Static, composite, caching, and Wikidata concept providers.
- Deterministic JSON serialization and content identifiers.
- Dependency-free interoperability with Metaformat semantic facts.
- Tests, modern packaging, and CI across supported Python versions.

### Changed

- `Concept("Q144")` no longer performs implicit network access. Use
  `WikidataProvider().get("Q144")` when enrichment is desired.
- Concepts are callable data objects rather than dynamically generated classes.
- Wikidata is an optional provider rather than the package's ontology substrate.
- Goal evaluation uses explicit criterion loss rather than an unspecified
  universal optimization function.

### Removed

- The non-functional multiprocessing `ai.Process` placeholder from the importable
  package. Its historical source remains under `docs/history/`.
- Python 2 behavior and network-dependent tests.

## [0.0.8]

- Historical WikiData-backed dynamic concept implementation.
