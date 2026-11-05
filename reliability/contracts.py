"""Global semantic and architecture contracts checked by the reliability gate."""
from __future__ import annotations

from collections import Counter
from typing import Any


class ContractViolation(RuntimeError):
    def __init__(self, code: str, message: str):
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message


def _fail(code: str, message: str) -> None:
    raise ContractViolation(code, message)


def validate_kernel_contract(kernel_journal: dict[str, Any]) -> dict[str, Any]:
    events = kernel_journal.get("events", [])
    if kernel_journal.get("schema_version") != 1:
        _fail("KERNEL_SCHEMA", "unsupported kernel journal schema")
    event_ids = [event.get("id") for event in events]
    if None in event_ids or len(event_ids) != len(set(event_ids)):
        _fail("APPEND_ONLY_JOURNAL", "kernel event IDs must be present and unique")
    counts = Counter(event.get("kind") for event in events)
    for event in events:
        record = event.get("record", {})
        if event.get("kind") == "relations" and record.get("relation_type") == "INDEPENDENT_CONFIRMED":
            rationale = record.get("rationale")
            if not isinstance(rationale, str) or not rationale.strip():
                _fail("INDEPENDENCE_RATIONALE_REQUIRED", "INDEPENDENT_CONFIRMED has no positive rationale")
    return {
        "status": "PASS",
        "events": len(events),
        "kind_counts": dict(sorted(counts.items())),
        "evidence_count": counts.get("evidences", 0),
        "decision_count": counts.get("decisions", 0),
    }


def validate_discovery_contract(analysis: dict[str, Any]) -> dict[str, Any]:
    boundaries = analysis.get("boundaries", {})
    temporal = analysis.get("temporal_guards", {})
    if boundaries.get("network_access") != "NONE":
        _fail("DISCOVERY_NETWORK", "discovery declares network access")
    if boundaries.get("credential_io") != "NOT_PERFORMED":
        _fail("DISCOVERY_CREDENTIAL_IO", "discovery declares credential I/O")
    if boundaries.get("base_kernel_journal") != "UNCHANGED":
        _fail("BASE_KERNEL_MUTATION", "production Kernel journal was not unchanged")
    if boundaries.get("evidence_created") != 0 or boundaries.get("kernel_decisions_created") != 0:
        _fail("DISCOVERY_EPISTEMIC_BOUNDARY", "discovery created Evidence or Decision")
    for key in ("opportunities_created", "business_evaluations_created", "experiment_plans_created"):
        if boundaries.get(key) != 0:
            _fail("DISCOVERY_BUSINESS_BOUNDARY", f"discovery created {key}")
    allowed_gap_types = {"QUALITY_GAP", "POSITIONING_GAP"}
    for group in analysis.get("gap_candidates", {}).values():
        for candidate in group:
            if candidate.get("gap_type") not in allowed_gap_types:
                _fail("FORBIDDEN_GAP_TYPE", str(candidate.get("gap_type")))
    if temporal.get("marketplace_temporal_mode") != "CROSS_SECTIONAL_ONLY":
        _fail("MARKETPLACE_TEMPORAL_MODE", "marketplace must remain CROSS_SECTIONAL_ONLY")
    if temporal.get("marketplace_item_creation_date_used_as_time_series") is not False:
        _fail("ITEM_CREATION_DATE_TIME_SERIES", "itemCreationDate cannot become a supply time series")
    if temporal.get("api_total_returned_verbatim_used_as_supply_volume") is not False:
        _fail("API_TOTAL_AS_MARKET_VOLUME", "API total cannot become market volume")
    forbidden = set(temporal.get("forbidden_operations", []))
    required_forbidden = {
        "SUPPLY_VELOCITY", "OFFER_GROWTH", "RECONSTRUCTED_SUPPLY_HISTORY",
        "TIMING_GAP", "ITEM_CREATION_DATE_TIME_SERIES", "API_TOTAL_AS_MARKET_VOLUME", "MARKET_SHARE",
    }
    if not required_forbidden.issubset(forbidden):
        _fail("TEMPORAL_GUARD_MISSING", "one or more forbidden marketplace operations are not guarded")
    return {"status": "PASS", "gap_types": sorted(allowed_gap_types), "marketplace_temporal_mode": "CROSS_SECTIONAL_ONLY"}


def _component_keys(configuration: dict[str, Any]) -> set[tuple[str, str]]:
    return {
        (str(item.get("canonical")), str(item.get("role")))
        for item in configuration.get("required_components", [])
    }


def _comparison_keys(items: list[dict[str, Any]]) -> set[tuple[str, str]]:
    keys: set[tuple[str, str]] = set()
    for item in items:
        component = item.get("demand_component") if isinstance(item, dict) else None
        if not isinstance(component, dict):
            component = item if isinstance(item, dict) else {}
        keys.add((str(component.get("canonical")), str(component.get("role"))))
    return keys


def validate_compositional_contract(analysis: dict[str, Any]) -> dict[str, Any]:
    comp = analysis.get("compositional_representation", {})
    configs = {item.get("configuration_id"): item for item in comp.get("demand_configurations", [])}
    comparisons = comp.get("comparisons", [])
    for config in configs.values():
        for item in config.get("constraint_terms", []):
            if item.get("role") != "constraint":
                _fail("ROLE_COLLAPSE", "constraint term lost its role")
        for item in config.get("context_terms", []):
            if item.get("role") != "context":
                _fail("ROLE_COLLAPSE", "context term lost its role")
        for item in config.get("use_case_terms", []):
            if item.get("role") != "use_case":
                _fail("ROLE_COLLAPSE", "use-case term lost its role")
    for comparison in comparisons:
        if comparison.get("same_listing_rule") is not True:
            _fail("CROSS_LISTING_COMPOSITION", "comparison does not enforce same-listing rule")
        config = configs.get(comparison.get("demand_configuration_id"))
        if config is None:
            _fail("COMPARISON_TRACEABILITY", "comparison references unknown demand configuration")
        required = _component_keys(config)
        matched = _comparison_keys(comparison.get("matched_required_components", []))
        status = comparison.get("comparison_status")
        if status == "FULL_CONFIGURATION_VISIBLE" and not required.issubset(matched):
            _fail("CROSS_LISTING_COMPONENT_COMPOSITION", "full configuration is not demonstrated inside one comparison/listing")
        if status == "GENERIC_TRAIT_ONLY_VISIBLE" and required and required.issubset(matched):
            _fail("GENERIC_TRAIT_COLLAPSE", "generic trait state contains every required component")
    return {
        "status": "PASS",
        "demand_configurations": len(configs),
        "comparisons": len(comparisons),
        "same_listing_rule": True,
    }


def validate_triage_contract(analysis: dict[str, Any], triage: dict[str, Any]) -> dict[str, Any]:
    if triage.get("mode") != "READ_ONLY_DETERMINISTIC":
        _fail("TRIAGE_MODE", "triage is not read-only deterministic")
    if triage.get("network_access") != "NOT_USED":
        _fail("TRIAGE_NETWORK", "triage used network")
    summary = triage.get("summary", {})
    raw = analysis.get("gap_candidates", {}).get("positioning", [])
    raw_ids = {item.get("gap_id") for item in raw}
    triage_raw = triage.get("raw_candidate_results", [])
    triage_ids = {item.get("candidate_id") for item in triage_raw}
    if raw_ids != triage_ids:
        _fail("TRIAGE_RAW_CANDIDATE_MUTATION", "triage raw candidate IDs differ from discovery")
    if summary.get("raw_positioning_gap_candidates") != len(raw):
        _fail("TRIAGE_COUNT", "triage raw count differs from discovery")
    canonical = triage.get("canonical_candidates", [])
    for item in canonical:
        members = item.get("raw_candidate_member_ids", [])
        if not members or any(member not in raw_ids for member in members):
            _fail("TRIAGE_DEDUP_PROVENANCE", "canonical scope lost raw-candidate provenance")
        if item.get("tier") not in {"A", "B", "C", None}:
            _fail("TRIAGE_TIER", "unknown tier")
    prohibited = triage.get("scope_boundary", {}).get("prohibited_outputs_not_created", [])
    for expected in ("Evidence", "Kernel Decision", "OpportunityCandidate"):
        if expected not in prohibited:
            _fail("TRIAGE_EPISTEMIC_BOUNDARY", f"triage boundary does not prohibit {expected}")
    return {
        "status": "PASS",
        "raw_candidates": len(raw),
        "canonical_scopes": len(canonical),
        "tiers": dict(sorted(Counter(item.get("tier") for item in canonical if item.get("tier")).items())),
    }


def validate_investigation_semantics(record: dict[str, Any]) -> dict[str, Any]:
    """Validate operational-vs-epistemic separation for synthetic/future records."""
    operational = record.get("operational_status")
    knowledge = record.get("knowledge_state")
    forbidden_pairs = {
        ("WATCHING", "SUPPORTED"),
        ("DOWNRANKED", "REFUTED"),
        ("STOPPED", "REFUTED"),
    }
    if (operational, knowledge) in forbidden_pairs:
        _fail("INVESTIGATION_EPISTEMIC_COLLAPSE", f"{operational} cannot imply {knowledge}")
    if operational == "READY_FOR_FURTHER_RESEARCH" and record.get("opportunity_candidate_created"):
        _fail("INVESTIGATION_BUSINESS_COLLAPSE", "READY_FOR_FURTHER_RESEARCH cannot create OpportunityCandidate")
    if record.get("investigation_observation_is_evidence"):
        _fail("INVESTIGATION_OBSERVATION_EVIDENCE_COLLAPSE", "InvestigationObservation cannot automatically become Evidence")
    return {"status": "PASS"}


def validate_candidate_investigation_artifact(payload: dict[str, Any]) -> dict[str, Any]:
    """Validate a persisted Candidate Investigation Layer artifact without giving it epistemic authority."""
    if payload.get("schema_version") != 1:
        _fail("INVESTIGATION_SCHEMA", "unsupported candidate investigation schema")
    records = payload.get("records")
    if not isinstance(records, list):
        _fail("INVESTIGATION_RECORDS", "candidate investigation records must be a list")
    statuses = Counter()
    for record in records:
        status = record.get("operational_status")
        statuses[status] += 1
        forbidden = {"knowledge_state", "evidence_id", "decision_id", "opportunity_candidate_id"}
        if forbidden & set(record):
            _fail("INVESTIGATION_AUTHORITY_LEAK", "candidate investigation record contains epistemic/business authority field")
        validate_investigation_semantics(record)
        for observation in record.get("investigation_observations", []):
            if observation.get("is_evidence") is True:
                _fail("INVESTIGATION_OBSERVATION_EVIDENCE_COLLAPSE", "persisted investigation observation is marked as Evidence")
        watch = record.get("watch")
        if watch is not None and status != "WATCHING":
            _fail("INVESTIGATION_WATCH_STATUS", "active watch object requires WATCHING operational status")
    return {"status": "PASS", "records": len(records), "statuses": dict(sorted(statuses.items()))}


def validate_semantic_shadow_artifact(
    manifest: dict[str, Any],
    proposals: dict[str, Any],
    validation: dict[str, Any],
    comparison: dict[str, Any],
) -> dict[str, Any]:
    """Validate that a Semantic Demand Shadow artifact has no authority leakage.

    This contract is intentionally additive. It does not alter the historical
    reliability baseline or make shadow output part of Kernel truth.
    """
    if manifest.get("schema_version") != 1:
        _fail("SEMANTIC_SHADOW_SCHEMA", "unsupported shadow manifest schema")
    if manifest.get("network_access") != "NONE":
        _fail("SEMANTIC_SHADOW_NETWORK", "shadow run declares network access")
    if manifest.get("credential_io") != "NOT_PERFORMED":
        _fail("SEMANTIC_SHADOW_CREDENTIAL_IO", "shadow run declares credential access")
    if manifest.get("kernel_mutation") is not False or manifest.get("engine_mutation") is not False:
        _fail("SEMANTIC_SHADOW_MUTATION", "shadow run declares Kernel/Engine mutation")
    if manifest.get("provider_name") not in {"DISABLED", "FAKE"}:
        _fail("SEMANTIC_SHADOW_PROVIDER", "Phase 2 permits only DISABLED or FAKE providers")

    proposal_rows = proposals.get("proposals")
    validation_rows = validation.get("results")
    comparison_rows = comparison.get("observations")
    if proposals.get("schema_version") != 1 or not isinstance(proposal_rows, list):
        _fail("SEMANTIC_SHADOW_PROPOSALS", "invalid proposals artifact")
    if validation.get("schema_version") != 1 or not isinstance(validation_rows, list):
        _fail("SEMANTIC_SHADOW_VALIDATION", "invalid validation artifact")
    if comparison.get("schema_version") != 1 or not isinstance(comparison_rows, list):
        _fail("SEMANTIC_SHADOW_COMPARISON", "invalid comparison artifact")

    authority_fields = {
        "evidence_id", "claim_id", "decision_id", "opportunity_candidate_id",
        "knowledge_state", "test_ready", "commercial_authorization",
    }
    allowed_statuses = {
        "VALID_SHADOW_PROPOSAL", "INVALID_SCHEMA", "INVALID_SOURCE_REFERENCE",
        "INVALID_OBSERVATION_REFERENCE", "INVALID_MARKET", "INVALID_PROFILE",
        "INVALID_SOURCE_HASH", "INVALID_SPAN", "INVALID_SPAN_HASH",
        "INVALID_SIGNAL_TYPE", "INVALID_COMPONENT", "INVALID_RELATION",
        "DUPLICATE_PROPOSAL",
    }
    for row in proposal_rows:
        if not isinstance(row, dict):
            _fail("SEMANTIC_SHADOW_PROPOSAL_ROW", "proposal row must be an object")
        if authority_fields & set(row):
            _fail("SEMANTIC_SHADOW_AUTHORITY_LEAK", "proposal contains authority field")
        if row.get("validation_status") not in allowed_statuses:
            _fail("SEMANTIC_SHADOW_VALIDATION_STATUS", "unknown proposal validation status")
        confidence = row.get("diagnostic_confidence")
        if confidence is not None and row.get("diagnostic_confidence_semantics") != "NON_AUTHORITATIVE_DIAGNOSTIC_ONLY":
            _fail("SEMANTIC_SHADOW_CONFIDENCE_AUTHORITY", "diagnostic confidence lacks non-authoritative label")

    categories = {
        "AGREEMENT_POSITIVE", "AGREEMENT_NEGATIVE", "SEMANTIC_ONLY",
        "REGEX_ONLY", "SEMANTIC_INVALID",
    }
    for row in comparison_rows:
        if not isinstance(row, dict) or row.get("comparison_category") not in categories:
            _fail("SEMANTIC_SHADOW_COMPARISON_CATEGORY", "unknown shadow comparison category")

    return {
        "status": "PASS",
        "proposals": len(proposal_rows),
        "validation_results": len(validation_rows),
        "comparisons": len(comparison_rows),
        "kernel_mutation": False,
        "engine_mutation": False,
    }


def validate_evidence_accumulation_artifact(
    manifest: dict[str, Any],
    clusters: dict[str, Any],
    investigation_questions: dict[str, Any],
    fusion_audit: dict[str, Any],
) -> dict[str, Any]:
    """Validate Evidence Accumulation isolation and the frozen readiness gate.

    This contract is additive and does not make accumulation output part of
    Kernel truth.  ``INVESTIGATION_READY`` authorizes only a question proposal.
    """
    if manifest.get("schema_version") != 1:
        _fail("EVIDENCE_ACCUMULATION_SCHEMA", "unsupported accumulation manifest schema")
    if manifest.get("evidence_cluster_schema_version") != "1.0.0":
        _fail("EVIDENCE_CLUSTER_SCHEMA", "unsupported EvidenceCluster schema")
    if manifest.get("fusion_protocol_version") != "1.0.0":
        _fail("FUSION_PROTOCOL_SCHEMA", "unsupported fusion protocol")
    if manifest.get("layer") != "EVIDENCE_ACCUMULATION" or manifest.get("mode") != "SHADOW_ONLY":
        _fail("EVIDENCE_ACCUMULATION_MODE", "accumulation layer must remain SHADOW_ONLY")
    if manifest.get("network_access") != "NONE":
        _fail("EVIDENCE_ACCUMULATION_NETWORK", "accumulation declares network access")
    if manifest.get("credential_io") != "NOT_PERFORMED" or manifest.get("real_llm_access") != "NOT_PERFORMED":
        _fail("EVIDENCE_ACCUMULATION_EXTERNAL_IO", "accumulation declares credential or real-LLM access")
    for field in (
        "kernel_mutation", "engine_mutation", "demand_signal_creation",
        "evidence_creation", "decision_creation", "opportunity_creation",
    ):
        if manifest.get(field) is not False:
            _fail("EVIDENCE_ACCUMULATION_AUTHORITY", f"{field} must be false")
    if manifest.get("global_truth_score") != "NOT_COMPUTED":
        _fail("EVIDENCE_ACCUMULATION_TRUTH_SCORE", "global truth score is forbidden")
    if manifest.get("majority_vote") != "NOT_USED":
        _fail("EVIDENCE_ACCUMULATION_MAJORITY_VOTE", "majority vote is forbidden")

    cluster_rows = clusters.get("clusters")
    question_rows = investigation_questions.get("proposals")
    if clusters.get("schema_version") != 1 or not isinstance(cluster_rows, list):
        _fail("EVIDENCE_ACCUMULATION_CLUSTERS", "invalid clusters artifact")
    if investigation_questions.get("schema_version") != 1 or not isinstance(question_rows, list):
        _fail("EVIDENCE_ACCUMULATION_QUESTIONS", "invalid question proposals artifact")
    if fusion_audit.get("schema_version") != 1:
        _fail("EVIDENCE_ACCUMULATION_AUDIT", "invalid fusion audit artifact")

    forbidden_authority_fields = {
        "evidence_id", "claim_id", "decision_id", "opportunity_candidate_id",
        "knowledge_state", "test_ready", "commercial_authorization",
        "truth_score", "support_score", "confidence_score",
    }
    ready_cluster_ids: set[str] = set()
    cluster_ids: set[str] = set()
    for row in cluster_rows:
        if not isinstance(row, dict):
            _fail("EVIDENCE_CLUSTER_ROW", "cluster row must be an object")
        if forbidden_authority_fields & set(row):
            _fail("EVIDENCE_CLUSTER_AUTHORITY_LEAK", "cluster contains forbidden authority/score field")
        if row.get("schema_version") != "1.0.0" or row.get("fusion_protocol_version") != "1.0.0":
            _fail("EVIDENCE_CLUSTER_VERSION", "cluster versions are invalid")
        if row.get("authority") != "NON_EVIDENCE_ACCUMULATION_ONLY":
            _fail("EVIDENCE_CLUSTER_AUTHORITY_LABEL", "cluster lacks non-Evidence authority label")
        status = row.get("status")
        if status not in {"ACCUMULATING", "INVESTIGATION_READY"}:
            _fail("EVIDENCE_CLUSTER_STATUS", "unknown cluster status")
        cluster_id = row.get("cluster_id")
        if not isinstance(cluster_id, str) or not cluster_id or cluster_id in cluster_ids:
            _fail("EVIDENCE_CLUSTER_ID", "cluster IDs must be present and unique")
        cluster_ids.add(cluster_id)
        metrics = row.get("metrics")
        checks = row.get("gate_checks")
        if not isinstance(metrics, dict) or not isinstance(checks, dict):
            _fail("EVIDENCE_CLUSTER_GATE", "cluster metrics/checks are missing")
        expected = {
            "min_valid_proposals": metrics.get("valid_proposals", -1) >= 5,
            "min_distinct_authors": metrics.get("distinct_authors", -1) >= 4,
            "min_distinct_containers": metrics.get("distinct_containers", -1) >= 3,
            "min_independent_source_families": metrics.get("independent_source_families", -1) >= 2,
            "min_same_configuration_proposals": metrics.get("same_configuration_proposals", -1) >= 4,
            "min_observation_span_days": (
                isinstance(metrics.get("observation_span_days"), (int, float))
                and not isinstance(metrics.get("observation_span_days"), bool)
                and metrics.get("observation_span_days") >= 7
            ),
            "zero_unresolved_critical_independent_contradictions": metrics.get("unresolved_critical_independent_contradictions") == 0,
        }
        if checks != expected:
            _fail("EVIDENCE_CLUSTER_GATE_DRIFT", "persisted gate checks do not match frozen thresholds")
        should_be_ready = all(expected.values())
        if (status == "INVESTIGATION_READY") != should_be_ready:
            _fail("EVIDENCE_CLUSTER_READY_DRIFT", "cluster status does not match frozen gate")
        if status == "INVESTIGATION_READY":
            ready_cluster_ids.add(cluster_id)

    question_cluster_ids: set[str] = set()
    for row in question_rows:
        if not isinstance(row, dict):
            _fail("INVESTIGATION_QUESTION_ROW", "question proposal must be an object")
        if forbidden_authority_fields & set(row):
            _fail("INVESTIGATION_QUESTION_AUTHORITY_LEAK", "question proposal contains authority/score field")
        if row.get("schema_version") != "1.0.0" or row.get("authority") != "QUESTION_PROPOSAL_ONLY":
            _fail("INVESTIGATION_QUESTION_SCHEMA", "question proposal schema/authority is invalid")
        cluster_id = row.get("cluster_id")
        if cluster_id not in ready_cluster_ids:
            _fail("INVESTIGATION_QUESTION_GATE_BYPASS", "question proposal references a non-ready cluster")
        if cluster_id in question_cluster_ids:
            _fail("INVESTIGATION_QUESTION_DUPLICATE", "more than one question proposal exists for a cluster")
        question_cluster_ids.add(cluster_id)
        if not isinstance(row.get("question"), str) or not row["question"].strip():
            _fail("INVESTIGATION_QUESTION_EMPTY", "question proposal is empty")

    if question_cluster_ids != ready_cluster_ids:
        _fail("INVESTIGATION_QUESTION_COVERAGE", "every ready cluster must have exactly one question proposal")

    return {
        "status": "PASS",
        "clusters": len(cluster_rows),
        "investigation_ready": len(ready_cluster_ids),
        "investigation_question_proposals": len(question_rows),
        "kernel_mutation": False,
        "engine_mutation": False,
        "evidence_creation": False,
        "decision_creation": False,
        "opportunity_creation": False,
    }


def validate_evidence_provenance_readiness_artifact(
    manifest: dict[str, Any],
    readiness: dict[str, Any],
) -> dict[str, Any]:
    """Validate non-authoritative provenance-readiness audit artifacts."""
    if manifest.get("schema_version") != 1 or readiness.get("schema_version") != 1:
        _fail("EVIDENCE_READINESS_SCHEMA", "unsupported provenance-readiness schema")
    if manifest.get("layer") != "EVIDENCE_ACCUMULATION_PROVENANCE_READINESS" or manifest.get("mode") != "SHADOW_ONLY":
        _fail("EVIDENCE_READINESS_MODE", "readiness audit must remain SHADOW_ONLY")
    if manifest.get("network_access") != "NONE":
        _fail("EVIDENCE_READINESS_NETWORK", "readiness audit declares network access")
    if manifest.get("credential_io") != "NOT_PERFORMED" or manifest.get("real_llm_access") != "NOT_PERFORMED":
        _fail("EVIDENCE_READINESS_EXTERNAL_IO", "readiness audit declares external model/credential access")
    for field in (
        "kernel_mutation", "engine_mutation", "demand_signal_creation",
        "evidence_creation", "decision_creation", "opportunity_creation",
    ):
        if manifest.get(field) is not False:
            _fail("EVIDENCE_READINESS_AUTHORITY", f"{field} must be false")
    if manifest.get("semantic_gate_assessment") != "NOT_PERFORMED":
        _fail("EVIDENCE_READINESS_SEMANTIC_OVERREACH", "readiness audit must not claim semantic gate assessment")
    if readiness.get("semantics") != "NECESSARY_PROVENANCE_PRECONDITIONS_ONLY_NOT_INVESTIGATION_READINESS":
        _fail("EVIDENCE_READINESS_SEMANTICS", "readiness semantics label is missing or invalid")

    metrics = readiness.get("metrics")
    checks = readiness.get("checks")
    if not isinstance(metrics, dict) or not isinstance(checks, dict):
        _fail("EVIDENCE_READINESS_METRICS", "readiness metrics/checks are missing")
    expected = {
        "min_distinct_authors": metrics.get("distinct_authors", -1) >= 4,
        "min_distinct_containers": metrics.get("distinct_containers", -1) >= 3,
        "min_independent_source_families": metrics.get("independent_source_families", -1) >= 2,
        "min_observation_span_days": (
            isinstance(metrics.get("observation_span_days"), (int, float))
            and not isinstance(metrics.get("observation_span_days"), bool)
            and metrics.get("observation_span_days") >= 7
        ),
    }
    if checks != expected:
        _fail("EVIDENCE_READINESS_GATE_DRIFT", "readiness checks do not match frozen provenance thresholds")
    expected_status = "PROVENANCE_CAPABLE" if all(expected.values()) else "PROVENANCE_BLOCKED"
    if readiness.get("status") != expected_status:
        _fail("EVIDENCE_READINESS_STATUS_DRIFT", "readiness status does not match checks")
    blockers = readiness.get("blockers")
    if blockers != [name for name, passed in expected.items() if not passed]:
        _fail("EVIDENCE_READINESS_BLOCKERS_DRIFT", "readiness blockers do not match failed checks")

    forbidden = {
        "evidence_id", "claim_id", "decision_id", "opportunity_candidate_id",
        "knowledge_state", "test_ready", "commercial_authorization", "truth_score",
    }
    if forbidden & set(readiness):
        _fail("EVIDENCE_READINESS_AUTHORITY_LEAK", "readiness artifact contains authority fields")

    return {
        "status": "PASS",
        "provenance_status": expected_status,
        "kernel_mutation": False,
        "engine_mutation": False,
        "evidence_creation": False,
        "decision_creation": False,
        "opportunity_creation": False,
    }


def validate_controlled_recollection_exit_control(payload: dict[str, Any]) -> dict[str, Any]:
    """Validate Phase 3.2 controlled recollection exit-control semantics."""
    if payload.get("schema_version") != 1:
        _fail("CONTROLLED_RECOLLECTION_SCHEMA", "unsupported exit-control schema")
    if payload.get("layer") != "EVIDENCE_CONTROLLED_RECOLLECTION_EXIT_CONTROL":
        _fail("CONTROLLED_RECOLLECTION_LAYER", "invalid exit-control layer")
    if payload.get("mode") != "SHADOW_VALIDATION_ONLY":
        _fail("CONTROLLED_RECOLLECTION_MODE", "exit control must remain shadow validation only")
    if payload.get("semantics") != "TECHNICAL_PROVENANCE_ADMISSIBILITY_ONLY_NOT_EVIDENCE_NOT_INVESTIGATION_READY":
        _fail("CONTROLLED_RECOLLECTION_SEMANTICS", "exit-control semantics label missing")
    if payload.get("automatic_promotion") is not False or payload.get("promotion_performed") is not False:
        _fail("CONTROLLED_RECOLLECTION_PROMOTION", "automatic/canonical promotion is forbidden")
    for field in ("kernel_mutation", "evidence_creation", "decision_creation", "opportunity_creation"):
        if payload.get(field) is not False:
            _fail("CONTROLLED_RECOLLECTION_AUTHORITY", f"{field} must be false")

    assessment = payload.get("candidate_assessment")
    checks = payload.get("checks")
    if not isinstance(assessment, dict) or not isinstance(checks, dict):
        _fail("CONTROLLED_RECOLLECTION_CHECKS", "candidate assessment/checks missing")
    expected_candidate = {
        "min_distinct_authors": assessment.get("distinct_authors", -1) >= 4,
        "min_distinct_containers": assessment.get("distinct_containers", -1) >= 3,
        "zero_duplicate_comment_ids": assessment.get("duplicate_comment_ids") == 0,
        "valid_author_fingerprints": assessment.get("invalid_author_fingerprints") == 0,
        "zero_raw_author_identity_fields": assessment.get("forbidden_raw_author_key_occurrences") == 0,
        "nonempty_candidate": assessment.get("rows", 0) > 0,
    }
    for name, expected in expected_candidate.items():
        if checks.get(name) is not expected:
            _fail("CONTROLLED_RECOLLECTION_GATE_DRIFT", f"{name} does not match frozen exit rule")

    required_boolean_checks = {
        *expected_candidate,
        "real_import_contract_ready",
        "canonical_community_unchanged",
        "isolated_reconstruction_performed",
        "provenance_capable",
        "zero_evidence_created",
        "zero_decision_created",
        "zero_opportunity_created",
    }
    if set(checks) != required_boolean_checks or not all(isinstance(checks[name], bool) for name in required_boolean_checks):
        _fail("CONTROLLED_RECOLLECTION_CHECK_SET", "exit-control check set is incomplete or non-boolean")

    expected_status = "PASS_ADMISSIBLE_FOR_EXPLICIT_PROMOTION_REVIEW" if all(checks.values()) else "BLOCKED_NO_PROMOTION"
    if payload.get("status") != expected_status:
        _fail("CONTROLLED_RECOLLECTION_STATUS_DRIFT", "status does not match exit checks")
    if payload.get("status", "").startswith("PASS_"):
        provenance = payload.get("provenance_readiness")
        if not isinstance(provenance, dict) or provenance.get("status") != "PROVENANCE_CAPABLE":
            _fail("CONTROLLED_RECOLLECTION_PROVENANCE", "PASS requires PROVENANCE_CAPABLE")
        counts = payload.get("authority_counts")
        if counts != {"evidences": 0, "decisions": 0, "opportunity_candidates": 0}:
            _fail("CONTROLLED_RECOLLECTION_AUTHORITY_COUNTS", "PASS requires zero authority objects")
    return {
        "status": "PASS",
        "exit_status": expected_status,
        "promotion_performed": False,
        "evidence_creation": False,
        "decision_creation": False,
        "opportunity_creation": False,
    }
