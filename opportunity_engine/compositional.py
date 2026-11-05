"""Deterministic, traceable configuration comparison for bounded discovery.

This module intentionally contains no I/O, model call, embedding, score, or
market inference.  It extracts only closed-vocabulary phrases that occur in
the supplied text and compares a demand configuration with one listing at a
time.  It is an application-layer diagnostic aid, not a Cognitive Kernel
truth-admission mechanism.
"""
from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from collections.abc import Iterable, Mapping
from typing import Any


CONFIGURATION_ELIGIBLE_SIGNAL_TYPES = frozenset({
    "FEATURE_REQUEST",
    "ALTERNATIVE_REQUEST",
    "UNMET_REQUEST",
    "RECURRING_COMPLAINT",
    "PURCHASE_INTENT",
    "NEW_USE_CASE",
})

CONFIGURATION_STATUS_EXTRACTED = "EXTRACTED"
CONFIGURATION_STATUS_INSUFFICIENT = "INSUFFICIENT_CONFIGURATION"

COMPARISON_FULL_CONFIGURATION_VISIBLE = "FULL_CONFIGURATION_VISIBLE"
COMPARISON_GENERIC_TRAIT_ONLY_VISIBLE = "GENERIC_TRAIT_ONLY_VISIBLE"
COMPARISON_NOT_DEMONSTRATED = "CONFIGURATION_NOT_DEMONSTRATED"
COMPARISON_INSUFFICIENT_SUPPLY_DESCRIPTION = "INSUFFICIENT_SUPPLY_DESCRIPTION"
COMPARISON_INSUFFICIENT_CONFIGURATION = "INSUFFICIENT_CONFIGURATION"


# Each rule is a closed, literal French phrase family.  A canonical label is
# only a stable comparison key for the matched literal variants; it does not
# add a component that was not explicitly present in the source text.
_COMPONENT_RULES: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    ("UNDER_SINK", "context", ("sous l evier",)),
    ("KITCHEN", "context", ("cuisine",)),
    ("BATHROOM", "context", ("salle de bain", "salle de bains")),
    ("SMALL_SPACE", "context", ("petit espace", "peu d espace")),
    ("CABINET", "required", ("armoire", "armoires", "placard", "placards")),
    ("FURNITURE", "required", ("meuble", "meubles")),
    ("SHELF", "required", ("etagere", "etageres")),
    ("DRAWER", "required", ("tiroir", "tiroirs")),
    ("ORGANIZER", "required", ("organisateur", "organisateurs")),
    ("COMPARTMENT", "required", ("compartiment", "compartiments")),
    ("BOX", "required", ("boite", "boites")),
    ("BASKET", "optional", ("panier", "paniers", "paniere", "panieres")),
    ("CAISSON", "required", ("caisson", "caissons")),
    ("COLUMN", "required", ("colonne", "colonnes")),
    ("PANTRY", "required", ("garde manger",)),
    ("TRASH_BIN", "required", ("poubelle", "poubelles")),
    ("ROLLING", "constraint", ("roulettes",)),
    ("SLIDING", "constraint", ("glisse", "coulissant", "coulissante", "coulissants", "coulissantes")),
    ("CLOSED_STORAGE", "constraint", ("fermer", "ferme", "fermee", "fermees", "portes", "rideau", "rideaux")),
    ("NARROW", "constraint", ("etroit", "etroite", "etroits", "etroites")),
    ("ADJUSTABLE", "constraint", ("reglable", "reglables")),
    ("DIMENSIONAL_FIT", "constraint", ("dimension", "dimensions")),
    ("ROUNDING", "constraint", ("arrondi", "arrondis")),
    ("ADJACENT_FRIDGE", "constraint", ("a cote du frigo",)),
    ("CLOTHING", "use_case", ("vetement", "vetements")),
    ("PLATES", "use_case", ("assiette", "assiettes")),
    ("OFFICE", "use_case", ("bureau",)),
    ("SEWING", "use_case", ("couture",)),
    ("NEEDLE", "use_case", ("aiguille", "aiguilles")),
    ("UMBRELLA", "use_case", ("parapluie", "parapluies")),
    ("LEAK", "optional", ("fuite",)),
    ("STORAGE", "optional", ("rangement", "rangements")),
)

_RELATION_RULES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("UNDER", ("sous l evier",)),
    ("BETWEEN", ("entre",)),
    ("ADJACENT_TO", ("a cote du frigo",)),
    ("NEAR_ENTRY", ("pres de la porte", "porte d entree")),
)

_AMBIGUOUS_CONFIGURATION_PHRASES = (
    "j hesite entre",
    "quelle disposition",
    "comment t y prendrais",
)


def _sha256(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _stable_id(prefix: str, *parts: str) -> str:
    encoded = json.dumps(parts, ensure_ascii=False, separators=(",", ":"))
    return "{}_{}".format(prefix, _sha256(encoded)[:24])


def _normalise_with_offsets(text: str) -> tuple[str, list[int]]:
    """Return a literal-comparison form and its offsets into ``text``.

    Accent and punctuation normalization is deliberately mechanical.  The
    offset map permits a reviewer to re-locate every emitted component in the
    original supplied field without persisting its prose a second time.
    """
    normalized: list[str] = []
    offsets: list[int] = []
    previous_was_space = False
    for index, character in enumerate(text.casefold()):
        decomposed = unicodedata.normalize("NFKD", character)
        emitted = False
        for unit in decomposed:
            if unicodedata.combining(unit):
                continue
            if unit.isalnum():
                normalized.append(unit)
                offsets.append(index)
                previous_was_space = False
                emitted = True
        if emitted:
            continue
        if not previous_was_space:
            normalized.append(" ")
            offsets.append(index)
            previous_was_space = True
    return "".join(normalized), offsets


def _normalise_phrase(value: str) -> str:
    normalized, _ = _normalise_with_offsets(value)
    return " ".join(normalized.split())


def _literal_spans(text: str, variants: Iterable[str]) -> list[tuple[int, int]]:
    normalized, offsets = _normalise_with_offsets(text)
    seen: set[tuple[int, int]] = set()
    spans: list[tuple[int, int]] = []
    for variant in variants:
        phrase = _normalise_phrase(variant)
        if not phrase:
            continue
        expression = re.compile(r"(?<![a-z0-9])" + re.escape(phrase) + r"(?![a-z0-9])")
        for match in expression.finditer(normalized):
            if match.start() >= len(offsets) or match.end() == 0:
                continue
            span = (offsets[match.start()], offsets[match.end() - 1] + 1)
            if span not in seen:
                seen.add(span)
                spans.append(span)
    return sorted(spans)


def _component(
    *,
    canonical: str,
    role: str,
    source_record_id: str,
    source_field: str,
    source_text: str,
    start: int,
    end: int,
) -> dict[str, Any]:
    return {
        "canonical": canonical,
        "role": role,
        "source": {
            "source_record_id": source_record_id,
            "field": source_field,
            "span": {"start": start, "end": end},
            "field_sha256": _sha256(source_text),
            "span_sha256": _sha256(source_text[start:end]),
        },
    }


def _extract_components(
    *,
    source_text: str,
    source_record_id: str,
    source_field: str,
    source_offset: int = 0,
    trace_text: str | None = None,
    component_rules: Iterable[tuple[str, str, tuple[str, ...]]] | None = None,
) -> list[dict[str, Any]]:
    text_for_trace = trace_text if trace_text is not None else source_text
    extracted: list[dict[str, Any]] = []
    for canonical, role, variants in (component_rules or _COMPONENT_RULES):
        for start, end in _literal_spans(source_text, variants):
            extracted.append(_component(
                canonical=canonical,
                role=role,
                source_record_id=source_record_id,
                source_field=source_field,
                source_text=text_for_trace,
                start=start + source_offset,
                end=end + source_offset,
            ))
    return sorted(extracted, key=lambda item: (
        item["source"]["span"]["start"], item["source"]["span"]["end"], item["canonical"]
    ))


def _extract_relations(
    *,
    source_text: str,
    source_record_id: str,
    source_field: str,
    source_offset: int = 0,
    trace_text: str | None = None,
    relation_rules: Iterable[tuple[str, tuple[str, ...]]] | None = None,
) -> list[dict[str, Any]]:
    text_for_trace = trace_text if trace_text is not None else source_text
    relations: list[dict[str, Any]] = []
    for relation_type, variants in (relation_rules or _RELATION_RULES):
        for start, end in _literal_spans(source_text, variants):
            relation = _component(
                canonical=relation_type,
                role="relation",
                source_record_id=source_record_id,
                source_field=source_field,
                source_text=text_for_trace,
                start=start + source_offset,
                end=end + source_offset,
            )
            relation["relation_type"] = relation.pop("canonical")
            relations.append(relation)
    return sorted(relations, key=lambda item: (
        item["source"]["span"]["start"], item["source"]["span"]["end"], item["relation_type"]
    ))


def _unique_components(components: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """Keep the earliest direct occurrence of each required matching key."""
    result: list[dict[str, Any]] = []
    seen: set[str] = set()
    for component in components:
        canonical = component["canonical"]
        if canonical not in seen:
            result.append(component)
            seen.add(canonical)
    return result


def _sentence_or_paragraph_fragments(text: str) -> list[tuple[int, int]]:
    """Split only on explicit punctuation/newlines, never inferred syntax."""
    fragments: list[tuple[int, int]] = []
    start = 0
    for match in re.finditer(r"[.!?;\n]+", text):
        end = match.start()
        while start < end and text[start].isspace():
            start += 1
        while end > start and text[end - 1].isspace():
            end -= 1
        if start < end:
            fragments.append((start, end))
        start = match.end()
    end = len(text)
    while start < end and text[start].isspace():
        start += 1
    while end > start and text[end - 1].isspace():
        end -= 1
    if start < end:
        fragments.append((start, end))
    return fragments or [(0, len(text))]


def _select_configuration_fragment(
    *, excerpt: str, source_record_id: str,
    component_rules: Iterable[tuple[str, str, tuple[str, ...]]] | None = None,
) -> tuple[int, int, list[dict[str, Any]]]:
    """Choose the densest explicit local configuration, with stable ties."""
    candidates: list[tuple[int, int, int, list[dict[str, Any]]]] = []
    for start, end in _sentence_or_paragraph_fragments(excerpt):
        fragment = excerpt[start:end]
        components = _extract_components(
            source_text=fragment,
            source_record_id=source_record_id,
            source_field="excerpt",
            source_offset=start,
            trace_text=excerpt,
            component_rules=component_rules,
        )
        non_optional = [item for item in components if item["role"] != "optional"]
        role_bonus = sum(item["role"] in {"constraint", "use_case"} for item in non_optional)
        candidates.append((len(non_optional) * 10 + role_bonus, start, end, components))
    _score, start, end, components = max(candidates, key=lambda item: (item[0], -item[1]))
    return start, end, components


def _rules_from_market_profile(market_profile: Any | None) -> tuple[
    Iterable[tuple[str, str, tuple[str, ...]]],
    Iterable[tuple[str, tuple[str, ...]]],
    tuple[str, ...],
    str | None,
]:
    if market_profile is None:
        return _COMPONENT_RULES, _RELATION_RULES, _AMBIGUOUS_CONFIGURATION_PHRASES, None
    component_rules = market_profile.compositional_component_rules()
    relation_rules = market_profile.compositional_relation_rules()
    ambiguous = tuple(market_profile.ambiguous_configuration_phrases)
    profile_tag = f"{market_profile.profile_id}:{market_profile.profile_version}:{market_profile.fingerprint}"
    return component_rules, relation_rules, ambiguous, profile_tag


def extract_demand_configuration(record: Mapping[str, Any], *, market_profile: Any | None = None) -> dict[str, Any]:
    """Extract a configuration only from literal terms in one demand signal.

    The returned spans are the traceability mechanism: a consumer can retrieve
    the original Observation with ``source_record_id`` and verify that every
    emitted component was present verbatim at the recorded offsets.
    """
    excerpt = record.get("excerpt")
    if not isinstance(excerpt, str):
        raise ValueError("demand record excerpt must be a string")
    signal_id = str(record.get("signal_id", ""))
    observation_id = str(record.get("observation_id", ""))
    source_record_id = str(record.get("source_record_id", ""))
    signal_type = str(record.get("signal_type", ""))
    seed_topics = [seed for seed in record.get("query_seeds", []) if isinstance(seed, str) and seed]
    if not signal_id or not observation_id or not source_record_id:
        raise ValueError("demand record must include signal, observation, and source record IDs")

    component_rules, relation_rules, ambiguous_phrases, profile_tag = _rules_from_market_profile(market_profile)
    fragment_start, fragment_end, components = _select_configuration_fragment(
        excerpt=excerpt,
        source_record_id=source_record_id,
        component_rules=component_rules,
    )
    # A local fragment with no explicit context can still be explicitly scoped
    # by a nearby source sentence (for example, "cette option ... salle de
    # bains").  Context is the only role allowed to extend beyond the selected
    # fragment; product components remain local and literal.
    if not any(item["role"] == "context" for item in components):
        all_source_components = _extract_components(
            source_text=excerpt,
            source_record_id=source_record_id,
            source_field="excerpt",
            component_rules=component_rules,
        )
        components.extend(item for item in all_source_components if item["role"] == "context")
    relations = _extract_relations(
        source_text=excerpt[fragment_start:fragment_end],
        source_record_id=source_record_id,
        source_field="excerpt",
        source_offset=fragment_start,
        trace_text=excerpt,
        relation_rules=relation_rules,
    )
    context_terms = [item for item in components if item["role"] == "context"]
    constraint_terms = [item for item in components if item["role"] == "constraint"]
    use_case_terms = [item for item in components if item["role"] == "use_case"]
    optional_components = [item for item in components if item["role"] == "optional"]
    required_components = _unique_components(
        item for item in components if item["role"] != "optional"
    )
    normalized_excerpt = _normalise_phrase(excerpt)
    limitations = [
        "Components come only from closed deterministic literal phrase rules and source spans.",
        "Required product components come from one deterministically selected sentence or paragraph fragment.",
        "Unrecognized wording is not converted into a component.",
        "A configuration is a demand-side proposal, not a finding or a market claim.",
    ]
    has_ambiguous_choice = any(_normalise_phrase(phrase) in normalized_excerpt for phrase in ambiguous_phrases)
    has_non_context_component = any(
        item["role"] in {"required", "constraint", "use_case"} for item in required_components
    )
    usable = (
        signal_type in CONFIGURATION_ELIGIBLE_SIGNAL_TYPES
        and bool(seed_topics)
        and len(required_components) >= 2
        and has_non_context_component
        and not has_ambiguous_choice
    )
    if not usable:
        limitations.append(
            "No explicit, uniquely usable configuration met the deterministic eligibility conditions."
        )
        if has_ambiguous_choice:
            limitations.append("The source presents unresolved alternative configurations.")

    configuration_id = _stable_id("dcfg", signal_id, source_record_id)
    return {
        "configuration_id": configuration_id,
        "source_signal_id": signal_id,
        "observation_id": observation_id,
        "source_record_id": source_record_id,
        "seed_topics": seed_topics,
        "original_signal_type": signal_type,
        "configuration_status": (
            CONFIGURATION_STATUS_EXTRACTED if usable else CONFIGURATION_STATUS_INSUFFICIENT
        ),
        "context_terms": context_terms,
        "constraint_terms": constraint_terms,
        "use_case_terms": use_case_terms,
        "required_components": required_components,
        "optional_components": optional_components,
        "relations": relations,
        "selected_source_fragment": {
            "field": "excerpt",
            "span": {"start": fragment_start, "end": fragment_end},
            "field_sha256": _sha256(excerpt),
        },
        "extraction_method": ("deterministic_fragment_and_closed_phrase_rules_v1" if profile_tag is None else "deterministic_market_profile_rules_v1:" + profile_tag),
        "limitations": limitations,
    }


def is_configuration_eligible(configuration: Mapping[str, Any]) -> bool:
    """Return whether this explicit demand proposal can enter comparison."""
    return (
        configuration.get("configuration_status") == CONFIGURATION_STATUS_EXTRACTED
        and configuration.get("original_signal_type") in CONFIGURATION_ELIGIBLE_SIGNAL_TYPES
        and bool(configuration.get("seed_topics"))
        and bool(configuration.get("required_components"))
    )


def _payload_from_listing_row(row: Mapping[str, Any]) -> dict[str, Any]:
    payload = row.get("content")
    if isinstance(payload, str):
        try:
            payload = json.loads(payload)
        except json.JSONDecodeError:
            return {}
    return dict(payload) if isinstance(payload, Mapping) else {}


def _aspect_texts(value: Any, *, prefix: str) -> list[tuple[str, str]]:
    """Read only explicit aspect/feature strings, never arbitrary payload data."""
    values: list[tuple[str, str]] = []
    if isinstance(value, str) and value.strip():
        return [(prefix, value)]
    if isinstance(value, Mapping):
        for key in ("name", "localizedName", "aspectName", "localizedAspectName", "value", "localizedValue"):
            candidate = value.get(key)
            if isinstance(candidate, str) and candidate.strip():
                values.append((prefix + "." + key, candidate))
            elif isinstance(candidate, list):
                for index, item in enumerate(candidate):
                    if isinstance(item, str) and item.strip():
                        values.append(("{}.{}[{}]".format(prefix, key, index), item))
        return values
    if isinstance(value, list):
        for index, item in enumerate(value):
            values.extend(_aspect_texts(item, prefix="{}[{}]".format(prefix, index)))
    return values


def _listing_text_fields(payload: Mapping[str, Any]) -> list[tuple[str, str]]:
    fields: list[tuple[str, str]] = []
    title = payload.get("title")
    if isinstance(title, str) and title.strip():
        fields.append(("title", title))
    categories = payload.get("categories")
    if isinstance(categories, list):
        for index, category in enumerate(categories):
            if isinstance(category, Mapping):
                name = category.get("categoryName")
                if isinstance(name, str) and name.strip():
                    fields.append(("categories.categoryName[{}]".format(index), name))
    for key in ("shortDescription", "description", "subtitle"):
        value = payload.get(key)
        if isinstance(value, str) and value.strip():
            fields.append((key, value))
    for key in ("localizedAspects", "aspects", "itemSpecifics", "features"):
        fields.extend(_aspect_texts(payload.get(key), prefix=key))
    return fields


def build_listing_configuration(row: Mapping[str, Any], *, market_profile: Any | None = None) -> dict[str, Any]:
    """Build one listing's textual representation from already present fields."""
    payload = _payload_from_listing_row(row)
    provenance = row.get("provenance")
    provenance = provenance if isinstance(provenance, Mapping) else {}
    listing_id = provenance.get("listing_id") or payload.get("itemId")
    source_record_id = provenance.get("source_record_id")
    if not isinstance(listing_id, str) or not listing_id:
        raise ValueError("listing configuration requires a stable listing ID")
    if not isinstance(source_record_id, str) or not source_record_id:
        raise ValueError("listing configuration requires a source record ID")
    query_seeds = provenance.get("origin_queries")
    if not isinstance(query_seeds, list):
        origin_query = provenance.get("origin_query")
        query_seeds = [origin_query] if isinstance(origin_query, str) and origin_query else []
    textual_fields = _listing_text_fields(payload)
    component_rules, _relation_rules, _ambiguous_phrases, profile_tag = _rules_from_market_profile(market_profile)
    components: list[dict[str, Any]] = []
    for field, text in textual_fields:
        components.extend(_extract_components(
            source_text=text,
            source_record_id=source_record_id,
            source_field=field,
            component_rules=component_rules,
        ))
    components = sorted(components, key=lambda item: (
        item["source"]["field"], item["source"]["span"]["start"], item["canonical"]
    ))
    return {
        "listing_configuration_id": _stable_id("lcfg", listing_id, source_record_id),
        "listing_id": listing_id,
        "source_record_id": source_record_id,
        "seed_topics": [seed for seed in query_seeds if isinstance(seed, str) and seed],
        "description_status": (
            "TEXTUAL_FIELDS_AVAILABLE" if textual_fields else COMPARISON_INSUFFICIENT_SUPPLY_DESCRIPTION
        ),
        "textual_fields_scanned": [field for field, _ in textual_fields],
        "components": components,
        "extraction_method": ("deterministic_closed_phrase_rules_v1" if profile_tag is None else "deterministic_market_profile_rules_v1:" + profile_tag),
        "limitations": [
            "Only title, category labels, aspects/features, and other already-present textual product fields are scanned.",
            "No network, product-page fetch, seller field, itemCreationDate, price, or API total is used for configuration matching.",
        ],
    }


def compare_demand_to_listing(
    demand_configuration: Mapping[str, Any], listing_configuration: Mapping[str, Any]
) -> dict[str, Any]:
    """Compare one demand configuration with exactly one listing configuration."""
    configuration_id = str(demand_configuration.get("configuration_id", ""))
    listing_configuration_id = str(listing_configuration.get("listing_configuration_id", ""))
    listing_id = str(listing_configuration.get("listing_id", ""))
    if not configuration_id or not listing_configuration_id or not listing_id:
        raise ValueError("comparison requires stable demand and listing configuration IDs")
    base = {
        "comparison_id": _stable_id("cmp", configuration_id, listing_configuration_id),
        "demand_configuration_id": configuration_id,
        "listing_configuration_id": listing_configuration_id,
        "listing_id": listing_id,
        "same_listing_rule": True,
    }
    if not is_configuration_eligible(demand_configuration):
        return {
            **base,
            "comparison_status": COMPARISON_INSUFFICIENT_CONFIGURATION,
            "matched_required_components": [],
            "unmatched_required_components": [],
            "limitations": ["No comparison is made without an explicit eligible demand configuration."],
        }
    if listing_configuration.get("description_status") != "TEXTUAL_FIELDS_AVAILABLE":
        return {
            **base,
            "comparison_status": COMPARISON_INSUFFICIENT_SUPPLY_DESCRIPTION,
            "matched_required_components": [],
            "unmatched_required_components": list(demand_configuration["required_components"]),
            "limitations": ["The listing has no allowed textual product field from which a configuration can be demonstrated."],
        }

    supply_by_component: dict[str, list[dict[str, Any]]] = {}
    for component in listing_configuration.get("components", []):
        canonical = component.get("canonical")
        if isinstance(canonical, str):
            supply_by_component.setdefault(canonical, []).append(component)
    matches: list[dict[str, Any]] = []
    unmatched: list[dict[str, Any]] = []
    for component in demand_configuration["required_components"]:
        canonical = component["canonical"]
        supply_evidence = supply_by_component.get(canonical, [])
        if supply_evidence:
            matches.append({
                "demand_component": component,
                "listing_component_evidence": supply_evidence,
            })
        else:
            unmatched.append(component)
    if not unmatched:
        status = COMPARISON_FULL_CONFIGURATION_VISIBLE
    elif matches:
        status = COMPARISON_GENERIC_TRAIT_ONLY_VISIBLE
    else:
        status = COMPARISON_NOT_DEMONSTRATED
    return {
        **base,
        "comparison_status": status,
        "matched_required_components": matches,
        "unmatched_required_components": unmatched,
        "limitations": [
            "All matched evidence is from this one listing configuration; components are never aggregated across listings.",
            "A non-full result is limited to the returned listing description and is not a market-absence claim.",
        ],
    }


def comparison_status_distribution(comparisons: Iterable[Mapping[str, Any]]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for comparison in comparisons:
        status = comparison.get("comparison_status")
        if isinstance(status, str):
            counts[status] = counts.get(status, 0) + 1
    return dict(sorted(counts.items()))


def has_traceable_positioning_mismatch(comparisons: Iterable[Mapping[str, Any]]) -> bool:
    """Return the bounded candidate condition without treating absence as fact.

    A generic overlap supplies a comparison basis, while a full same-listing
    match suppresses a false gap.  Non-demonstration and insufficient listing
    descriptions remain unresolved and therefore cannot create a candidate.
    """
    statuses = {
        comparison.get("comparison_status")
        for comparison in comparisons
        if isinstance(comparison.get("comparison_status"), str)
    }
    return (
        COMPARISON_GENERIC_TRAIT_ONLY_VISIBLE in statuses
        and COMPARISON_FULL_CONFIGURATION_VISIBLE not in statuses
    )
