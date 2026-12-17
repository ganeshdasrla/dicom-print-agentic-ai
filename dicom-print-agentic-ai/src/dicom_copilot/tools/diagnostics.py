"""Deterministic read-only utilities, suitable for future MCP adapters."""

import json
import re
from collections import Counter
from pathlib import Path

from pydantic import ValidationError

from dicom_copilot.models.contracts import (
    ConfigurationComparison,
    ConfigurationDifference,
    ConfigurationValidation,
    DicomMetadata,
    EvidenceValidation,
    LogAnalysis,
    ValidationIssue,
)
from dicom_copilot.models.domain import ApplicationConfiguration, Evidence, LogEntry, LogLevel
from dicom_copilot.repositories.local import DataRepository, RepositoryError, contained_path


def parse_application_logs(content: str) -> list[LogEntry]:
    if len(content.encode()) > 4_000_000:
        raise ValueError("Log exceeds 4 MB")
    entries = []
    for number, line in enumerate(content.splitlines(), 1):
        if line.strip():
            try:
                entries.append(LogEntry.model_validate_json(line))
            except ValueError as exc:
                raise ValueError(f"Invalid structured log record at line {number}") from exc
    return entries


def filter_errors_by_job(entries: list[LogEntry], job_id: str) -> list[LogEntry]:
    return [
        entry
        for entry in entries
        if entry.job_id == job_id and entry.level in {LogLevel.ERROR, LogLevel.CRITICAL}
    ]


def analyze_logs(content: str, job_id: str | None = None) -> LogAnalysis:
    entries = parse_application_logs(content)
    selected = [entry for entry in entries if job_id is None or entry.job_id == job_id]
    errors = [entry for entry in selected if entry.level in {LogLevel.ERROR, LogLevel.CRITICAL}]
    return LogAnalysis(
        job_id=job_id,
        total_entries=len(selected),
        error_count=len(errors),
        errors=errors,
        event_counts=dict(Counter(entry.event for entry in selected)),
    )


def load_application_configuration(root: Path, reference: str) -> dict:
    value = json.loads(contained_path(root, reference).read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("Configuration must be a JSON object")
    return value


def compare_configurations(before: dict, after: dict) -> ConfigurationComparison:
    differences = []

    def visit(left: dict, right: dict, prefix: str = "") -> None:
        for key in sorted(left.keys() | right.keys()):
            pointer = prefix + "/" + key.replace("~", "~0").replace("/", "~1")
            if key not in left:
                differences.append(
                    ConfigurationDifference(field=pointer, kind="added", after=right[key])
                )
            elif key not in right:
                differences.append(
                    ConfigurationDifference(field=pointer, kind="removed", before=left[key])
                )
            elif isinstance(left[key], dict) and isinstance(right[key], dict):
                visit(left[key], right[key], pointer)
            elif type(left[key]) is not type(right[key]) or left[key] != right[key]:
                differences.append(
                    ConfigurationDifference(
                        field=pointer, kind="changed", before=left[key], after=right[key]
                    )
                )

    visit(before, after)
    return ConfigurationComparison(differences=differences)


def identify_missing_fields(configuration: dict, required: list[str]) -> list[str]:
    return [key for key in required if key not in configuration or configuration[key] in (None, "")]


def validate_configuration(configuration: dict, rules: dict) -> ConfigurationValidation:
    """Synthetic peer profile validation; does not establish DICOM conformance."""
    issues = []

    def issue(code: str, field: str, message: str) -> None:
        issues.append(ValidationIssue(code=code, field=field, message=message))

    for field in identify_missing_fields(configuration, rules["required_fields"]):
        issue("MISSING_FIELD", field, "Mandatory application configuration field is missing")
    try:
        ApplicationConfiguration.model_validate(configuration)
    except ValidationError as exc:
        for error in exc.errors():
            if error["type"] != "missing":
                field = ".".join(map(str, error["loc"]))
                code = (
                    "INVALID_ENDPOINT" if field in {"remote_ip", "remote_port"} else "INVALID_FIELD"
                )
                issue(code, field, error["msg"])
    called_ae = configuration.get("called_ae_title")
    if called_ae is not None and called_ae != rules["peer"]["called_ae_title"]:
        issue(
            "AE_TITLE_MISMATCH", "called_ae_title", "Called AE differs from synthetic peer profile"
        )
    modality, film = configuration.get("modality"), configuration.get("film_size_id")
    if isinstance(modality, str) and modality in rules["film_sizes"] and film is not None:
        if film not in rules["film_sizes"][modality]:
            issue(
                "UNSUPPORTED_FILM_SIZE",
                "film_size_id",
                "Film size unsupported by synthetic profile",
            )
    layout = configuration.get("image_display_format")
    if layout is not None:
        match = (
            re.fullmatch(r"STANDARD\\([1-9]\d?),([1-9]\d?)", layout)
            if isinstance(layout, str)
            else None
        )
        if match is None or int(match[1]) * int(match[2]) > rules["max_image_boxes"]:
            issue(
                "INVALID_LAYOUT",
                "image_display_format",
                "Invalid synthetic layout syntax or capacity",
            )
    box = configuration.get("image_box", {})
    if isinstance(box, dict):
        for field, expected in rules["image_box"].items():
            actual = box.get(field)
            if actual != expected or type(actual) is not type(expected):
                issue(
                    "INVALID_IMAGE_BOX",
                    f"image_box.{field}",
                    f"Synthetic profile requires {expected}",
                )
    version = str(configuration.get("application_version", ""))
    expected = rules["profile_by_major"].get(version.split(".")[0])
    if expected and configuration.get("profile_version") != expected:
        issue(
            "UPGRADE_INCOMPATIBILITY",
            "profile_version",
            "Application/configuration profiles differ",
        )
    retry = configuration.get("retry_count", 0)
    if isinstance(retry, int) and retry > 0 and configuration.get("deduplicate_retries") is False:
        issue(
            "DUPLICATE_RETRY_RISK", "deduplicate_retries", "Retries lack application deduplication"
        )
    return ConfigurationValidation(
        valid=not issues, rule_profile=rules["profile_id"], issues=issues
    )


def read_dicom_metadata(root: Path, reference: str) -> DicomMetadata:
    import pydicom

    path = contained_path(root, reference)
    dataset = pydicom.dcmread(path, stop_before_pixels=True)
    pixels = pydicom.dcmread(path, specific_tags=[0x7FE00010], defer_size=1)

    def text(keyword: str) -> str | None:
        return str(dataset.get(keyword)) if keyword in dataset else None

    return DicomMetadata(
        sop_class_uid=text("SOPClassUID"),
        sop_instance_uid=text("SOPInstanceUID"),
        modality=text("Modality"),
        film_size_id=text("FilmSizeID"),
        image_display_format=text("ImageDisplayFormat"),
        contains_pixel_data=0x7FE00010 in pixels,
    )


def validate_evidence_references(
    repository: DataRepository, evidence: list[Evidence], required_ids: list[str]
) -> EvidenceValidation:
    problems = []
    index = {item.evidence_id: item for item in evidence}
    if len(index) != len(evidence):
        problems.append("Duplicate evidence identifiers")
    for identifier in required_ids:
        item = index.get(identifier)
        if item is None:
            problems.append(f"{identifier}: unknown evidence identifier")
            continue
        try:
            reference, separator, fragment = item.source_reference.partition("#")
            if not separator or not fragment:
                raise ValueError("Missing selector")
            prefixes = {
                "application_log": "diagnostic/application_logs/",
                "dicom_log": "diagnostic/dicom_logs/",
                "configuration": "diagnostic/configurations/",
                "print_job": "diagnostic/print_jobs/",
                "synthetic_incident": "incidents/synthetic_incidents/",
            }
            if not reference.startswith(prefixes.get(item.source_type, "unsupported-source/")):
                raise ValueError("Evidence source type does not match reference")
            content = repository.read_text(reference)
            if reference.endswith(".jsonl"):
                matches = [
                    entry
                    for entry in parse_application_logs(content)
                    if entry.evidence_id == fragment
                ]
                if len(matches) != 1 or matches[0].message != item.relevant_content:
                    raise ValueError("Log evidence mismatch")
                if (
                    matches[0].modality != item.modality
                    or matches[0].application_version != item.application_version
                    or matches[0].timestamp != item.timestamp
                    or matches[0].synthetic != item.synthetic
                ):
                    raise ValueError("Log scope mismatch")
            else:
                value = json.loads(content)
                if isinstance(value, dict):
                    if value.get("modality") != item.modality:
                        raise ValueError("JSON evidence modality mismatch")
                    if value.get("application_version") != item.application_version:
                        raise ValueError("JSON evidence version mismatch")
                if fragment != "/":
                    for token in fragment.lstrip("/").split("/"):
                        token = token.replace("~1", "/").replace("~0", "~")
                        value = value[int(token)] if isinstance(value, list) else value[token]
                if json.dumps(value, sort_keys=True) != item.relevant_content:
                    raise ValueError("JSON evidence mismatch")
        except (RepositoryError, ValueError, KeyError, IndexError, TypeError, OSError) as exc:
            problems.append(f"{identifier}: {type(exc).__name__}")
    return EvidenceValidation(valid=not problems, checked=len(required_ids), problems=problems)
