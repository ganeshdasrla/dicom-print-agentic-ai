"""Shared, provider-neutral contracts. Synthetic profiles are not DICOM conformance rules."""

from datetime import date, datetime
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    HttpUrl,
    field_validator,
    model_validator,
)

Identifier = Annotated[str, Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]{0,79}$")]
Text = Annotated[str, Field(min_length=1, max_length=20000)]


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True, allow_inf_nan=False)


class Modality(StrEnum):
    MR = "MR"
    CT = "CT"
    DXR = "DXR"


class AgentRole(StrEnum):
    SUPERVISOR = "supervisor"
    RESEARCH = "research"
    DIAGNOSTIC = "diagnostic"
    INCIDENT = "incident"
    RESOLUTION = "resolution"
    REFLECTION = "reflection"


class SourceType(StrEnum):
    PUBLIC_DOCUMENT = "public_document"
    PUBLIC_INCIDENT = "public_incident"
    APPLICATION_LOG = "application_log"
    DICOM_LOG = "dicom_log"
    CONFIGURATION = "configuration"
    PRINT_JOB = "print_job"
    SYNTHETIC_INCIDENT = "synthetic_incident"
    DICOM_DATASET = "dicom_dataset"


class VerificationStatus(StrEnum):
    UNVERIFIED = "unverified"
    REFERENCE_VALIDATED = "reference_validated"
    INDEPENDENTLY_VERIFIED = "independently_verified"
    REJECTED = "rejected"


class ReflectionDecision(StrEnum):
    ACCEPT = "ACCEPT"
    REINVESTIGATE = "REINVESTIGATE"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"
    ESCALATE = "ESCALATE"


class TaskStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETE = "complete"
    BLOCKED = "blocked"


class JobStatus(StrEnum):
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    DUPLICATED = "duplicated"


class LogLevel(StrEnum):
    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


class UserRequest(Model):
    request_id: Identifier
    text: Text
    modalities: list[Modality] = Field(default_factory=list)
    created_at: AwareDatetime


class InvestigationTask(Model):
    task_id: Identifier
    agent: AgentRole
    objective: Text
    depends_on: list[Identifier] = Field(default_factory=list)
    status: TaskStatus = TaskStatus.PENDING


class InvestigationPlan(Model):
    plan_id: Identifier
    request_id: Identifier
    tasks: list[InvestigationTask] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_dependencies(self) -> "InvestigationPlan":
        ids = {task.task_id for task in self.tasks}
        if len(ids) != len(self.tasks):
            raise ValueError("Task identifiers must be unique")
        pending = {task.task_id: set(task.depends_on) for task in self.tasks}
        if any(not deps <= ids for deps in pending.values()):
            raise ValueError("Unknown task dependency")
        resolved: set[str] = set()
        while pending:
            ready = {key for key, deps in pending.items() if deps <= resolved}
            if not ready:
                raise ValueError("Cyclic task dependencies")
            resolved.update(ready)
            pending = {key: deps for key, deps in pending.items() if key not in ready}
        return self


class ApplicationConfiguration(Model):
    configuration_id: Identifier
    application_version: Annotated[str, Field(min_length=1, max_length=40)]
    modality: Modality
    calling_ae_title: Annotated[str, Field(min_length=1, max_length=16)]
    called_ae_title: Annotated[str, Field(min_length=1, max_length=16)]
    remote_ip: str
    remote_port: Annotated[int, Field(strict=True, ge=1, le=65535)]
    film_size_id: Annotated[str, Field(min_length=1, max_length=32)]
    image_display_format: Annotated[str, Field(min_length=1, max_length=64)]
    timeout_seconds: Annotated[float, Field(gt=0, le=600)] = 30
    retry_count: Annotated[int, Field(strict=True, ge=0, le=10)] = 0
    deduplicate_retries: bool = True
    profile_version: str = "1"
    image_box: dict[str, int | str] = Field(default_factory=dict)

    @field_validator("remote_ip")
    @classmethod
    def valid_ip(cls, value: str) -> str:
        from ipaddress import ip_address

        return str(ip_address(value))

    @field_validator("calling_ae_title", "called_ae_title")
    @classmethod
    def valid_ae(cls, value: str) -> str:
        if value != value.strip() or "\\" in value or not all(32 <= ord(c) <= 126 for c in value):
            raise ValueError("AE Title must be printable ASCII without backslash or edge spaces")
        return value


class PrintJob(Model):
    job_id: Identifier
    scenario_id: Identifier
    configuration_id: Identifier
    modality: Modality
    application_version: Text
    status: JobStatus
    created_at: AwareDatetime
    attempts: int = Field(ge=1, le=11)
    copies_produced: int = Field(ge=0)
    correlation_id: Identifier
    synthetic: Literal[True] = True


class LogEntry(Model):
    evidence_id: Identifier
    timestamp: AwareDatetime
    level: LogLevel
    job_id: Identifier
    scenario_id: Identifier
    component: Text
    event: Identifier
    message: Text
    modality: Modality
    application_version: Text
    synthetic: Literal[True] = True
    protocol_origin: Literal["not_applicable", "simulated", "protocol_stack"] = "not_applicable"


class Evidence(Model):
    evidence_id: Identifier
    source_type: SourceType
    source_reference: Text
    relevant_content: Text
    application_version: str | None = None
    modality: Modality | None = None
    timestamp: AwareDatetime | None = None
    verification_status: VerificationStatus = VerificationStatus.UNVERIFIED
    synthetic: bool


class RootCause(Model):
    root_cause_id: Identifier
    description: Text
    evidence_ids: list[Identifier] = Field(min_length=1)
    confidence: float = Field(ge=0, le=1)
    hypothesis: bool = True


class ResolutionRecommendation(Model):
    recommendation_id: Identifier
    description: Text
    steps: list[Text] = Field(min_length=1)
    evidence_ids: list[Identifier] = Field(min_length=1)
    root_cause_ids: list[Identifier] = Field(default_factory=list)
    requires_human_approval: Literal[True] = True
    validation_steps: list[Text] = Field(min_length=1)


class IncidentRecord(Model):
    incident_id: Identifier
    scenario_id: Identifier
    title: Text
    modality: Modality
    application_version: Text
    symptoms: list[Text] = Field(min_length=1)
    expected_root_cause: Text
    expected_resolution: Text
    evidence_ids: list[Identifier] = Field(min_length=1)
    synthetic: Literal[True] = True


class AgentFinding(Model):
    finding_id: Identifier
    agent: AgentRole
    summary: Text
    evidence_ids: list[Identifier] = Field(min_length=1)
    uncertainties: list[Text] = Field(default_factory=list)


class ReflectionResult(Model):
    decision: ReflectionDecision
    rationale: Text
    reviewed_evidence_ids: list[Identifier] = Field(default_factory=list)
    conflicts: list[Text] = Field(default_factory=list)
    requested_tasks: list[InvestigationTask] = Field(default_factory=list)

    @model_validator(mode="after")
    def acceptance_needs_evidence(self) -> "ReflectionResult":
        if self.decision == ReflectionDecision.ACCEPT:
            if not self.reviewed_evidence_ids or self.conflicts:
                raise ValueError("ACCEPT requires reviewed evidence and no unresolved conflicts")
        return self


class InvestigationState(Model):
    investigation_id: Identifier
    request: UserRequest
    plan: InvestigationPlan | None = None
    evidence: list[Evidence] = Field(default_factory=list)
    findings: list[AgentFinding] = Field(default_factory=list)
    root_causes: list[RootCause] = Field(default_factory=list)
    recommendations: list[ResolutionRecommendation] = Field(default_factory=list)
    reflection: ReflectionResult | None = None
    reinvestigation_count: int = Field(default=0, ge=0, le=3)


class DataSource(Model):
    source_id: Identifier
    url: HttpUrl
    document_title: Text
    category: Literal["research", "incident", "diagnostic"]
    version: Text
    usage_conditions: Text
    license_url: HttpUrl | None = None
    retrieval_date: date | None = None
    intended_agent: AgentRole
    collection_mode: Literal["metadata_only", "github_api"] = "metadata_only"
    download_permitted: bool = False
    status: Literal["pending", "available", "unavailable", "restricted", "collected"] = "pending"
    last_checked_at: datetime | None = None
    notes: str = ""


class EvaluationCase(Model):
    case_id: Identifier
    scenario_id: Identifier
    input_job_ids: list[Identifier] = Field(min_length=1)
    expected_root_cause: Text
    expected_resolution: Text
    required_evidence_ids: list[Identifier] = Field(min_length=1)
    expected_rule_codes: list[Identifier] = Field(default_factory=list)
    synthetic: Literal[True] = True
