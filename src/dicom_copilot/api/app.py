"""Minimal read-only Phase 1 API. Run on loopback; no live-system operations."""

import logging
import time
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import Field, JsonValue

from dicom_copilot.core.settings import Settings
from dicom_copilot.models.contracts import (
    ConfigurationComparison,
    ConfigurationValidation,
    LogAnalysis,
    Scenario,
)
from dicom_copilot.models.domain import (
    DataSource,
    Evidence,
    Identifier,
    IncidentRecord,
    Model,
    PrintJob,
)
from dicom_copilot.repositories.local import (
    DataRepository,
    LocalDataRepository,
    RecordNotFound,
    RepositoryError,
)
from dicom_copilot.tools.diagnostics import (
    analyze_logs,
    compare_configurations,
    validate_configuration,
)

logger = logging.getLogger("dicom_copilot.audit")
MAX_BODY_BYTES = 262144


class BodyLimitMiddleware:
    """Bound POST bodies before JSON parsing, including chunked bodies."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] != "POST":
            return await self.app(scope, receive, send)
        body = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            body.extend(message.get("body", b""))
            if len(body) > MAX_BODY_BYTES:
                return await JSONResponse(
                    status_code=413, content={"detail": "Request body exceeds 256 KiB"}
                )(scope, receive, send)
            if not message.get("more_body", False):
                break
        consumed = False

        async def replay():
            nonlocal consumed
            if not consumed:
                consumed = True
                return {"type": "http.request", "body": bytes(body), "more_body": False}
            return await receive()

        await self.app(scope, replay, send)


class Health(Model):
    status: str = "ok"
    phase: int = 1
    llm_required: bool = False


class LogAnalysisRequest(Model):
    scenario_id: Identifier
    job_id: Identifier | None = None
    log_kind: str = Field(default="application", pattern="^(application|dicom)$")


class ConfigurationRequest(Model):
    configuration: dict[str, JsonValue]


class ComparisonRequest(Model):
    before: dict[str, JsonValue]
    after: dict[str, JsonValue]


class ScenarioDetails(Model):
    scenario: Scenario
    configurations: list[dict[str, JsonValue]]
    print_jobs: list[PrintJob]
    incident: IncidentRecord
    evidence: list[Evidence]


def create_app(
    settings: Settings | None = None, repository: DataRepository | None = None
) -> FastAPI:
    settings = settings or Settings.from_environment()
    repo = repository or LocalDataRepository(settings.data_root)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        from dicom_copilot.observability.logging import configure_logging

        configure_logging()
        yield

    application = FastAPI(
        title="DICOM Print Application Copilot",
        version="0.1.0",
        description=(
            "Phase 1 deterministic diagnostics over synthetic data. No LLM or live DICOM access."
        ),
        lifespan=lifespan,
    )
    application.add_middleware(BodyLimitMiddleware)

    @application.middleware("http")
    async def audit(request: Request, call_next):
        request_id = str(uuid.uuid4())
        started = time.monotonic()
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        # No request bodies, raw logs, identifiers or user-provided paths in audit messages.
        route = request.scope.get("route")
        logger.info(
            "request_completed",
            extra={
                "request_id": request_id,
                "method": request.method,
                "route": route.path if route else "unmatched",
                "status_code": response.status_code,
                "elapsed_ms": round((time.monotonic() - started) * 1000, 2),
            },
        )
        return response

    @application.exception_handler(RecordNotFound)
    async def missing(_: Request, __: RecordNotFound):
        return JSONResponse(status_code=404, content={"detail": "Requested record was not found"})

    @application.exception_handler(RepositoryError)
    async def unavailable(_: Request, __: RepositoryError):
        return JSONResponse(
            status_code=503, content={"detail": "Server data unavailable or invalid"}
        )

    @application.get("/health", response_model=Health, tags=["health"])
    def health() -> Health:
        return Health()

    @application.get(
        "/api/v1/data/sources",
        response_model=list[DataSource],
        tags=["data"],
        responses={503: {"description": "Source manifest unavailable"}},
    )
    def sources():
        return repo.sources()

    @application.get("/api/v1/scenarios", response_model=list[Scenario], tags=["data"])
    def scenarios():
        return repo.scenarios()

    @application.get(
        "/api/v1/scenarios/{scenario_id}",
        response_model=ScenarioDetails,
        tags=["data"],
        responses={404: {"description": "Scenario not found"}},
    )
    def scenario(scenario_id: Identifier):
        item = repo.scenario(scenario_id)
        return ScenarioDetails(
            scenario=item,
            configurations=[repo.read_json(ref) for ref in item.configuration_references],
            print_jobs=[repo.print_job(identifier) for identifier in item.job_ids],
            incident=repo.incident(item.incident_id),
            evidence=[entry for entry in repo.evidence() if entry.evidence_id in item.evidence_ids],
        )

    @application.get(
        "/api/v1/print-jobs/{job_id}",
        response_model=PrintJob,
        tags=["data"],
        responses={404: {"description": "Print job not found"}},
    )
    def job(job_id: Identifier):
        return repo.print_job(job_id)

    @application.post(
        "/api/v1/diagnostics/analyze-logs",
        response_model=LogAnalysis,
        tags=["diagnostics"],
        responses={
            400: {"description": "Invalid log or job/scenario mismatch"},
            404: {"description": "Scenario not found"},
        },
    )
    def logs(payload: LogAnalysisRequest):
        item = repo.scenario(payload.scenario_id)
        if payload.job_id is not None and payload.job_id not in item.job_ids:
            raise HTTPException(400, "Job does not belong to the selected scenario")
        reference = item.application_log if payload.log_kind == "application" else item.dicom_log
        try:
            return analyze_logs(repo.read_text(reference), payload.job_id)
        except ValueError as exc:
            raise HTTPException(400, "Stored log is not valid structured JSONL") from exc

    @application.post(
        "/api/v1/diagnostics/validate-configuration",
        response_model=ConfigurationValidation,
        tags=["diagnostics"],
    )
    def validate(payload: ConfigurationRequest):
        return validate_configuration(
            payload.configuration, repo.read_json("validation/dicom_rules.json")
        )

    @application.post(
        "/api/v1/diagnostics/compare-configurations",
        response_model=ConfigurationComparison,
        tags=["diagnostics"],
    )
    def compare(payload: ComparisonRequest):
        return compare_configurations(payload.before, payload.after)

    return application


app = create_app()
