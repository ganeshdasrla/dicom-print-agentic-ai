"""Typed diagnostic and API contracts."""

from typing import Literal

from pydantic import Field, JsonValue

from dicom_copilot.models.domain import Identifier, LogEntry, Model


class ValidationIssue(Model):
    code: Identifier
    field: str
    message: str


class ConfigurationValidation(Model):
    valid: bool
    rule_profile: str
    issues: list[ValidationIssue]


class ConfigurationDifference(Model):
    field: str
    kind: Literal["added", "removed", "changed"]
    before: JsonValue = None
    after: JsonValue = None


class ConfigurationComparison(Model):
    differences: list[ConfigurationDifference]


class LogAnalysis(Model):
    job_id: Identifier | None
    total_entries: int
    error_count: int
    errors: list[LogEntry]
    event_counts: dict[str, int]
    protocol_origin: Literal["simulated"] = "simulated"


class EvidenceValidation(Model):
    valid: bool
    checked: int
    problems: list[str]


class DicomMetadata(Model):
    sop_class_uid: str | None = None
    sop_instance_uid: str | None = None
    modality: str | None = None
    film_size_id: str | None = None
    image_display_format: str | None = None
    contains_pixel_data: bool


class Scenario(Model):
    scenario_id: Identifier
    title: str
    modality: str
    job_ids: list[Identifier] = Field(min_length=1)
    configuration_references: list[str]
    application_log: str
    dicom_log: str
    incident_id: Identifier
    evidence_ids: list[Identifier]
    evaluation_case_id: Identifier
    synthetic: Literal[True] = True
    protocol_origin: Literal["simulated"] = "simulated"
