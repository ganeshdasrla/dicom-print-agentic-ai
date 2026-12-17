"""Offline corpus integrity gate; not a clinical or DICOM conformance evaluation."""

import json
from pathlib import Path

from dicom_copilot.models.domain import EvaluationCase
from dicom_copilot.repositories.local import LocalDataRepository
from dicom_copilot.tools.diagnostics import (
    load_application_configuration,
    parse_application_logs,
    validate_configuration,
    validate_evidence_references,
)


def validate_data(root: Path, evaluation_root: Path) -> list[str]:
    repository = LocalDataRepository(root)
    problems = []
    scenarios = repository.scenarios()
    if len(scenarios) != 15 or len({item.scenario_id for item in scenarios}) != 15:
        problems.append("Expected 15 distinct scenarios")
    repository.sources()
    evidence = repository.evidence()
    evidence_ids = [item.evidence_id for item in evidence]
    problems.extend(validate_evidence_references(repository, evidence, evidence_ids).problems)
    rules = repository.read_json("validation/dicom_rules.json")
    seen_jobs = set()
    for scenario in scenarios:
        incident = repository.incident(scenario.incident_id)
        case = EvaluationCase.model_validate_json(
            (evaluation_root / f"{scenario.evaluation_case_id}.json").read_text(encoding="utf-8")
        )
        if case.scenario_id != scenario.scenario_id or incident.scenario_id != scenario.scenario_id:
            problems.append(f"{scenario.scenario_id}: scenario cross-reference mismatch")
        if (
            case.input_job_ids != scenario.job_ids
            or case.required_evidence_ids != scenario.evidence_ids
        ):
            problems.append(f"{scenario.scenario_id}: evaluation references mismatch")
        if incident.evidence_ids != scenario.evidence_ids:
            problems.append(f"{scenario.scenario_id}: incident evidence mismatch")
        if (incident.expected_root_cause, incident.expected_resolution) != (
            case.expected_root_cause,
            case.expected_resolution,
        ):
            problems.append(f"{scenario.scenario_id}: ground truth mismatch")
        for job_id in scenario.job_ids:
            job = repository.print_job(job_id)
            if job.scenario_id != scenario.scenario_id or job_id in seen_jobs:
                problems.append(f"{job_id}: job scope or uniqueness mismatch")
            seen_jobs.add(job_id)
        for reference in [scenario.application_log, scenario.dicom_log]:
            for entry in parse_application_logs(repository.read_text(reference)):
                if (
                    entry.job_id not in scenario.job_ids
                    or entry.scenario_id != scenario.scenario_id
                ):
                    problems.append(f"{reference}: log scope mismatch")
        configuration = load_application_configuration(root, scenario.configuration_references[0])
        result = validate_configuration(configuration, rules)
        actual_codes = {item.code for item in result.issues}
        if actual_codes != set(case.expected_rule_codes):
            problems.append(
                f"{scenario.scenario_id}: expected rules {case.expected_rule_codes}, "
                f"got {actual_codes}"
            )
        for identifier in scenario.evidence_ids:
            if identifier not in evidence_ids:
                problems.append(f"{identifier}: missing evidence")
    glossary = repository.read_json("shared/domain_glossary.json")["terms"]
    terms = {term["term_id"] for term in glossary}
    if len(terms) != len(glossary):
        problems.append("Duplicate glossary identifiers")
    for term in glossary:
        if not set(term["related_terms"]) <= terms:
            problems.append(f"{term['term_id']}: broken glossary relation")
    for reference in root.rglob("*.json"):
        if "public" not in reference.parts:
            json.loads(reference.read_text(encoding="utf-8"))
    return problems
