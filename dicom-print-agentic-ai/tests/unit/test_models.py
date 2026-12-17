from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from dicom_copilot.models.domain import (
    ApplicationConfiguration,
    InvestigationPlan,
    InvestigationTask,
    ReflectionResult,
    UserRequest,
)


@pytest.mark.parametrize(
    "change",
    [
        {"remote_port": 0},
        {"remote_port": 65536},
        {"remote_port": True},
        {"remote_ip": "not-an-ip"},
        {"called_ae_title": "A" * 17},
        {"called_ae_title": "BAD\\AE"},
        {"calling_ae_title": " leading"},
        {"calling_ae_title": "测试"},
        {"timeout_seconds": -1},
        {"unknown_setting": True},
    ],
)
def test_configuration_rejects_invalid_input(repository, change):
    config = repository.read_json("diagnostic/configurations/CFG-001.json")
    with pytest.raises(ValidationError):
        ApplicationConfiguration.model_validate({**config, **change})


def test_request_requires_timezone_and_safe_identifier():
    with pytest.raises(ValidationError):
        UserRequest(request_id="../escape", text="Investigate", created_at=datetime.now(UTC))
    with pytest.raises(ValidationError):
        UserRequest(request_id="REQ-1", text="Investigate", created_at=datetime(2026, 1, 1))


def test_reflection_outcomes_and_acceptance_gate():
    for decision in ("REINVESTIGATE", "INSUFFICIENT_EVIDENCE", "ESCALATE"):
        assert (
            ReflectionResult(decision=decision, rationale="Evidence incomplete").decision
            == decision
        )
    with pytest.raises(ValidationError):
        ReflectionResult(decision="ACCEPT", rationale="No citations")
    with pytest.raises(ValidationError):
        ReflectionResult(
            decision="ACCEPT",
            rationale="Conflicting",
            reviewed_evidence_ids=["EV-1"],
            conflicts=["Version mismatch"],
        )
    assert ReflectionResult(decision="ACCEPT", rationale="Reviewed", reviewed_evidence_ids=["EV-1"])


@pytest.mark.parametrize("dependencies", [["T-1"], ["UNKNOWN"]])
def test_plan_rejects_cycles_and_unknown_dependencies(dependencies):
    task = InvestigationTask(
        task_id="T-1", agent="diagnostic", objective="Check logs", depends_on=dependencies
    )
    with pytest.raises(ValidationError):
        InvestigationPlan(plan_id="P-1", request_id="R-1", tasks=[task])
