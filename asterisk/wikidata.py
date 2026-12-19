"""Optional Wikidata concept provider with injectable transport and caching."""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Mapping, MutableMapping
from datetime import datetime, timezone
from typing import Any

from .concepts import Concept, Evidence
from .data import Identifier, freeze_json, thaw_json
from .providers import ConceptNotFound, ProviderError

API_URL = "https://www.wikidata.org/w/api.php"
ENTITY_URL = "https://www.wikidata.org/wiki/{identifier}"
DEFAULT_USER_AGENT = "asterisk-python/0.1 (+https://github.com/mindey/asterisk)"

Transport = Callable[
    [str, Mapping[str, str], float, Mapping[str, str]],
    Mapping[str, Any],
]


def _default_transport(
    url: str,
    params: Mapping[str, str],
    timeout: float,
    headers: Mapping[str, str],
) -> Mapping[str, Any]:
    target = f"{url}?{urllib.parse.urlencode(params)}"
    request = urllib.request.Request(target, headers=dict(headers))
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.load(response)
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise ProviderError(f"Wikidata request failed: {exc}") from exc


def _entity_id(identifier: Identifier | str) -> str:
    if isinstance(identifier, Identifier):
        if identifier.namespace not in {"wd", "wikidata"}:
            raise ConceptNotFound(f"Wikidata cannot resolve {identifier}")
        value = identifier.value
    else:
        value = identifier.strip()
        if value.startswith("wd:"):
            value = value[3:]
        elif value.startswith("wikidata:"):
            value = value[len("wikidata:") :]
    if not value or value[0] not in {"Q", "P", "L"} or not value[1:].isdigit():
        raise ConceptNotFound(f"Invalid Wikidata entity identifier: {identifier!r}")
    return value


def _language_values(value: Mapping[str, Any], field: str) -> dict[str, str]:
    result: dict[str, str] = {}
    for language, item in value.get(field, {}).items():
        if isinstance(item, Mapping) and isinstance(item.get("value"), str):
            result[language] = item["value"]
    return result


def _aliases(value: Mapping[str, Any]) -> dict[str, list[str]]:
    result: dict[str, list[str]] = {}
    for language, items in value.get("aliases", {}).items():
        aliases = [
            item["value"]
            for item in items
            if isinstance(item, Mapping) and isinstance(item.get("value"), str)
        ]
        if aliases:
            result[language] = aliases
    return result


def _normalize_datavalue(value: Any) -> Any:
    if not isinstance(value, Mapping):
        return thaw_json(freeze_json(value))
    if "id" in value and isinstance(value["id"], str):
        return f"wd:{value['id']}"
    if "amount" in value:
        unit = value.get("unit")
        if isinstance(unit, str) and unit.startswith("http"):
            unit = "wd:" + unit.rsplit("/", 1)[-1]
        return {
            "amount": value.get("amount"),
            "unit": unit,
            "lower_bound": value.get("lowerBound"),
            "upper_bound": value.get("upperBound"),
        }
    if "time" in value:
        calendar = value.get("calendarmodel")
        if isinstance(calendar, str) and calendar.startswith("http"):
            calendar = "wd:" + calendar.rsplit("/", 1)[-1]
        return {
            "time": value.get("time"),
            "precision": value.get("precision"),
            "timezone": value.get("timezone"),
            "calendar_model": calendar,
        }
    return thaw_json(freeze_json(value))


def _claim_values(value: Mapping[str, Any]) -> dict[str, list[Any]]:
    result: dict[str, list[Any]] = {}
    for property_id, statements in value.get("claims", {}).items():
        values: list[Any] = []
        for statement in statements:
            mainsnak = statement.get("mainsnak", {}) if isinstance(statement, Mapping) else {}
            snaktype = mainsnak.get("snaktype")
            datavalue = mainsnak.get("datavalue")
            if snaktype == "value" and isinstance(datavalue, Mapping):
                values.append(_normalize_datavalue(datavalue.get("value")))
            elif snaktype in {"novalue", "somevalue"}:
                values.append({"snaktype": snaktype})
        if values:
            result[f"wd:{property_id}"] = values
    return result


class WikidataProvider:
    """Resolve Wikidata entities without making network access implicit.

    Constructing this provider performs no I/O. Calls to :meth:`get` or
    :meth:`search` use the injected transport and cache.
    """

    def __init__(
        self,
        *,
        languages: tuple[str, ...] | list[str] = ("en",),
        include_claims: bool = False,
        timeout: float = 15.0,
        user_agent: str = DEFAULT_USER_AGENT,
        transport: Transport | None = None,
        cache: MutableMapping[str, Concept] | None = None,
    ) -> None:
        normalized_languages = tuple(dict.fromkeys(languages))
        if not normalized_languages:
            raise ValueError("At least one language is required")
        if timeout <= 0:
            raise ValueError("timeout must be positive")
        self.languages = normalized_languages
        self.include_claims = include_claims
        self.timeout = float(timeout)
        self.user_agent = user_agent
        self.transport = transport or _default_transport
        self.cache = {} if cache is None else cache

    @property
    def headers(self) -> dict[str, str]:
        return {"User-Agent": self.user_agent, "Accept": "application/json"}

    def get(self, identifier: Identifier | str) -> Concept:
        entity_id = _entity_id(identifier)
        cache_key = f"wd:{entity_id}"
        if cache_key in self.cache:
            return self.cache[cache_key]

        props = "labels|descriptions|aliases"
        if self.include_claims:
            props += "|claims"
        payload = self.transport(
            API_URL,
            {
                "action": "wbgetentities",
                "ids": entity_id,
                "format": "json",
                "formatversion": "2",
                "props": props,
                "languages": "|".join(self.languages),
                "languagefallback": "1",
            },
            self.timeout,
            self.headers,
        )
        entities = payload.get("entities", {})
        entity = entities.get(entity_id) if isinstance(entities, Mapping) else None
        if not isinstance(entity, Mapping) or entity.get("missing") is not None:
            raise ConceptNotFound(cache_key)

        evidence = Evidence(
            cache_key,
            locator=ENTITY_URL.format(identifier=entity_id),
            retrieved_at=datetime.now(timezone.utc).isoformat(),
            metadata={
                "provider": "wikidata",
                "revision": entity.get("lastrevid"),
                "modified": entity.get("modified"),
            },
        )
        concept = Concept(
            cache_key,
            labels=_language_values(entity, "labels"),
            descriptions=_language_values(entity, "descriptions"),
            aliases=_aliases(entity),
            properties=_claim_values(entity) if self.include_claims else {},
            evidence=[evidence],
        )
        self.cache[cache_key] = concept
        return concept

    def search(self, text: str, *, limit: int = 10) -> tuple[Concept, ...]:
        if not text.strip():
            raise ValueError("search text cannot be empty")
        if limit <= 0:
            raise ValueError("limit must be positive")
        language = self.languages[0]
        payload = self.transport(
            API_URL,
            {
                "action": "wbsearchentities",
                "search": text,
                "language": language,
                "uselang": language,
                "limit": str(limit),
                "format": "json",
                "formatversion": "2",
            },
            self.timeout,
            self.headers,
        )
        results = []
        for item in payload.get("search", []):
            if not isinstance(item, Mapping) or not item.get("id"):
                continue
            entity_id = str(item["id"])
            labels = {language: item["label"]} if item.get("label") else {}
            descriptions = {language: item["description"]} if item.get("description") else {}
            aliases = {language: item.get("aliases", [])} if item.get("aliases") else {}
            concept = Concept(
                f"wd:{entity_id}",
                labels=labels,
                descriptions=descriptions,
                aliases=aliases,
                evidence=[
                    Evidence(
                        f"wd:{entity_id}",
                        locator=ENTITY_URL.format(identifier=entity_id),
                        metadata={"provider": "wikidata-search", "query": text},
                    )
                ],
            )
            results.append(concept)
        return tuple(results)


def get_json(identifier: Identifier | str, **provider_options: Any) -> dict[str, Any]:
    """Compatibility helper returning the normalized concept as a dictionary."""
    return WikidataProvider(**provider_options).get(identifier).to_dict()
