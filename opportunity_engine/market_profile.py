"""Declarative market profiles for profile-driven opportunity discovery.

A Market Profile contains market-specific *vocabulary and observation rules*.
It does not contain truth, candidate ranking, business decisions, or commercial
status. Loading a profile never performs network I/O and never mutates data.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re
from typing import Any, Mapping


class MarketProfileError(ValueError):
    """Raised when a declarative market profile is malformed or unsafe."""


_ALLOWED_COMPONENT_ROLES = {"context", "required", "constraint", "use_case", "optional"}
_ALLOWED_SIGNAL_TYPES = {
    "PURCHASE_INTENT",
    "UNMET_REQUEST",
    "RECURRING_COMPLAINT",
    "ALTERNATIVE_REQUEST",
    "FEATURE_REQUEST",
    "NEW_USE_CASE",
    "PRICE_FRUSTRATION",
    "GENERAL_INTEREST",
    "URGENCY",
}
_REQUIRED_SOURCE_FAMILIES = {
    "SEARCH_TREND",
    "MARKETPLACE_COMMERCE",
    "COMMUNITY_CONVERSATION",
}


def _canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _sha256(value: Any) -> str:
    return hashlib.sha256(_canonical_json(value).encode("utf-8")).hexdigest()


def _strings(value: Any, *, field: str, allow_empty: bool = False) -> tuple[str, ...]:
    if not isinstance(value, list):
        raise MarketProfileError(f"{field} must be a list")
    result = tuple(item.strip() for item in value if isinstance(item, str) and item.strip())
    if not allow_empty and not result:
        raise MarketProfileError(f"{field} must contain at least one non-empty string")
    if len(result) != len(value):
        raise MarketProfileError(f"{field} must contain only non-empty strings")
    if len(set(result)) != len(result):
        raise MarketProfileError(f"{field} must not contain duplicates")
    return result


@dataclass(frozen=True)
class ComponentRule:
    canonical: str
    role: str
    variants: tuple[str, ...]


@dataclass(frozen=True)
class RelationRule:
    relation_type: str
    variants: tuple[str, ...]


@dataclass(frozen=True)
class SignalRule:
    signal_type: str
    persisted: bool
    rationale: str
    patterns: tuple[str, ...]
    requires_context: bool = True


@dataclass(frozen=True)
class MarketProfile:
    schema_version: int
    profile_id: str
    profile_version: str
    market_id: str
    territory: str
    geo: str
    language: str
    seed_topics: tuple[str, ...]
    source_families: tuple[str, ...]
    context_terms: tuple[str, ...]
    signal_rules: tuple[SignalRule, ...]
    component_rules: tuple[ComponentRule, ...]
    relation_rules: tuple[RelationRule, ...]
    ambiguous_configuration_phrases: tuple[str, ...]
    marketplace_temporal_mode: str
    raw: Mapping[str, Any]
    fingerprint: str

    def compositional_component_rules(self) -> tuple[tuple[str, str, tuple[str, ...]], ...]:
        return tuple((r.canonical, r.role, r.variants) for r in self.component_rules)

    def compositional_relation_rules(self) -> tuple[tuple[str, tuple[str, ...]], ...]:
        return tuple((r.relation_type, r.variants) for r in self.relation_rules)


def profile_from_mapping(value: Mapping[str, Any]) -> MarketProfile:
    if not isinstance(value, Mapping):
        raise MarketProfileError("market profile must be an object")
    if value.get("schema_version") != 1:
        raise MarketProfileError("schema_version must be 1")

    identity = value.get("identity")
    if not isinstance(identity, Mapping):
        raise MarketProfileError("identity must be an object")
    required_identity = ("profile_id", "profile_version", "market_id", "territory", "geo", "language")
    for field in required_identity:
        if not isinstance(identity.get(field), str) or not identity[field].strip():
            raise MarketProfileError(f"identity.{field} must be a non-empty string")

    seed_topics = _strings(value.get("seed_topics"), field="seed_topics")
    source_families = _strings(value.get("source_families"), field="source_families")
    if set(source_families) != _REQUIRED_SOURCE_FAMILIES:
        raise MarketProfileError("source_families must be exactly SEARCH_TREND, MARKETPLACE_COMMERCE, COMMUNITY_CONVERSATION")

    community = value.get("community")
    if not isinstance(community, Mapping):
        raise MarketProfileError("community must be an object")
    context_terms = _strings(community.get("context_terms"), field="community.context_terms")
    signal_rules_raw = community.get("signal_rules")
    if not isinstance(signal_rules_raw, list) or not signal_rules_raw:
        raise MarketProfileError("community.signal_rules must be a non-empty list")
    signal_rules: list[SignalRule] = []
    seen_signal_keys: set[tuple[str, str]] = set()
    for index, raw in enumerate(signal_rules_raw):
        if not isinstance(raw, Mapping):
            raise MarketProfileError(f"community.signal_rules[{index}] must be an object")
        signal_type = raw.get("signal_type")
        if signal_type not in _ALLOWED_SIGNAL_TYPES:
            raise MarketProfileError(f"unsupported signal_type: {signal_type!r}")
        rationale = raw.get("rationale")
        if not isinstance(rationale, str) or not rationale.strip():
            raise MarketProfileError("signal rule rationale must be non-empty")
        persisted = raw.get("persisted")
        if not isinstance(persisted, bool):
            raise MarketProfileError("signal rule persisted must be boolean")
        requires_context = raw.get("requires_context", True)
        if not isinstance(requires_context, bool):
            raise MarketProfileError("signal rule requires_context must be boolean")
        patterns = _strings(raw.get("patterns"), field=f"community.signal_rules[{index}].patterns")
        for pattern in patterns:
            try:
                re.compile(pattern)
            except re.error as exc:
                raise MarketProfileError(f"invalid regex in {signal_type}: {pattern!r}") from exc
        key = (signal_type, rationale)
        if key in seen_signal_keys:
            raise MarketProfileError("duplicate signal rule")
        seen_signal_keys.add(key)
        signal_rules.append(SignalRule(signal_type, persisted, rationale.strip(), patterns, requires_context))

    compositional = value.get("compositional")
    if not isinstance(compositional, Mapping):
        raise MarketProfileError("compositional must be an object")
    components_raw = compositional.get("components")
    if not isinstance(components_raw, list) or not components_raw:
        raise MarketProfileError("compositional.components must be a non-empty list")
    component_rules: list[ComponentRule] = []
    component_names: set[str] = set()
    for index, raw in enumerate(components_raw):
        if not isinstance(raw, Mapping):
            raise MarketProfileError(f"compositional.components[{index}] must be an object")
        canonical = raw.get("canonical")
        role = raw.get("role")
        if not isinstance(canonical, str) or not canonical.strip():
            raise MarketProfileError("component canonical must be non-empty")
        canonical = canonical.strip()
        if canonical in component_names:
            raise MarketProfileError(f"duplicate component canonical: {canonical}")
        if role not in _ALLOWED_COMPONENT_ROLES:
            raise MarketProfileError(f"invalid component role for {canonical}: {role}")
        variants = _strings(raw.get("variants"), field=f"compositional.components[{index}].variants")
        component_names.add(canonical)
        component_rules.append(ComponentRule(canonical, role, variants))

    relations_raw = compositional.get("relations", [])
    if not isinstance(relations_raw, list):
        raise MarketProfileError("compositional.relations must be a list")
    relation_rules: list[RelationRule] = []
    relation_names: set[str] = set()
    for index, raw in enumerate(relations_raw):
        if not isinstance(raw, Mapping):
            raise MarketProfileError(f"compositional.relations[{index}] must be an object")
        relation_type = raw.get("relation_type")
        if not isinstance(relation_type, str) or not relation_type.strip():
            raise MarketProfileError("relation_type must be non-empty")
        relation_type = relation_type.strip()
        if relation_type in relation_names:
            raise MarketProfileError(f"duplicate relation_type: {relation_type}")
        variants = _strings(raw.get("variants"), field=f"compositional.relations[{index}].variants")
        relation_names.add(relation_type)
        relation_rules.append(RelationRule(relation_type, variants))

    ambiguous = _strings(
        compositional.get("ambiguous_configuration_phrases", []),
        field="compositional.ambiguous_configuration_phrases",
        allow_empty=True,
    )

    marketplace = value.get("marketplace")
    if not isinstance(marketplace, Mapping):
        raise MarketProfileError("marketplace must be an object")
    temporal_mode = marketplace.get("temporal_mode")
    if temporal_mode != "CROSS_SECTIONAL_ONLY":
        raise MarketProfileError("marketplace.temporal_mode must be CROSS_SECTIONAL_ONLY")

    raw_copy = json.loads(json.dumps(value, ensure_ascii=False))
    return MarketProfile(
        schema_version=1,
        profile_id=identity["profile_id"].strip(),
        profile_version=identity["profile_version"].strip(),
        market_id=identity["market_id"].strip(),
        territory=identity["territory"].strip(),
        geo=identity["geo"].strip(),
        language=identity["language"].strip(),
        seed_topics=seed_topics,
        source_families=source_families,
        context_terms=context_terms,
        signal_rules=tuple(signal_rules),
        component_rules=tuple(component_rules),
        relation_rules=tuple(relation_rules),
        ambiguous_configuration_phrases=ambiguous,
        marketplace_temporal_mode=temporal_mode,
        raw=raw_copy,
        fingerprint=_sha256(raw_copy),
    )


def load_market_profile(path: str | Path) -> MarketProfile:
    try:
        payload = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise MarketProfileError("unable to read market profile") from exc
    return profile_from_mapping(payload)
