"""Asterisk: provider-neutral decision modeling over concepts and states."""

from .actions import (
    ADD,
    REMOVE,
    SET,
    Action,
    ActionAssessment,
    DecisionProblem,
    Effect,
    InapplicableAction,
    Outcome,
    OutcomeAssessment,
    Plan,
    PlanAssessment,
    PlanScenario,
    PlanScenarioAssessment,
    PlanTraceStep,
    Scenario,
)
from .concepts import (
    DESIRED,
    HYPOTHETICAL,
    OBSERVED,
    PLANNED,
    PREDICTED,
    Concept,
    Entity,
    Evidence,
    Instance,
    get_lang,
)
from .data import (
    DataError,
    FrozenMap,
    Identifier,
    canonical_json,
    concept_identifier,
    content_id,
    freeze_json,
    thaw_json,
)
from .goals import (
    Assessment,
    AtLeast,
    AtMost,
    Between,
    CloseTo,
    Criterion,
    CriterionAssessment,
    Equals,
    Goal,
    OneOf,
    Target,
    TargetResult,
    target_from_dict,
)
from .metaformat import semantic_records_from_state, state_from_semantic_facts
from .providers import (
    CachingConceptProvider,
    CompositeConceptProvider,
    ConceptNotFound,
    ConceptProvider,
    ProviderError,
    StaticConceptProvider,
)
from .serialization import dumps, from_data, loads, to_data
from .state import (
    Assertion,
    Change,
    Coordinate,
    State,
    StateConflict,
    StateDelta,
)

__version__ = "0.1.0a1"

__all__ = [
    "ADD",
    "DESIRED",
    "HYPOTHETICAL",
    "OBSERVED",
    "PLANNED",
    "PREDICTED",
    "REMOVE",
    "SET",
    "Action",
    "ActionAssessment",
    "Assertion",
    "Assessment",
    "AtLeast",
    "AtMost",
    "Between",
    "CachingConceptProvider",
    "Change",
    "CloseTo",
    "CompositeConceptProvider",
    "Concept",
    "ConceptNotFound",
    "ConceptProvider",
    "Coordinate",
    "Criterion",
    "CriterionAssessment",
    "DataError",
    "DecisionProblem",
    "Effect",
    "Entity",
    "Equals",
    "Evidence",
    "FrozenMap",
    "Goal",
    "Identifier",
    "InapplicableAction",
    "Instance",
    "OneOf",
    "Outcome",
    "OutcomeAssessment",
    "Plan",
    "PlanAssessment",
    "PlanScenario",
    "PlanScenarioAssessment",
    "PlanTraceStep",
    "ProviderError",
    "Scenario",
    "State",
    "StateConflict",
    "StateDelta",
    "StaticConceptProvider",
    "Target",
    "TargetResult",
    "WikidataProvider",
    "canonical_json",
    "concept_identifier",
    "content_id",
    "dumps",
    "freeze_json",
    "from_data",
    "get_lang",
    "loads",
    "semantic_records_from_state",
    "state_from_semantic_facts",
    "target_from_dict",
    "thaw_json",
    "to_data",
]


def __getattr__(name: str):
    """Load network-capable providers only when explicitly requested."""
    if name == "WikidataProvider":
        from .wikidata import WikidataProvider

        return WikidataProvider
    raise AttributeError(name)


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(__all__))
