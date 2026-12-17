import pytest
from fastapi.testclient import TestClient

from dicom_copilot.api.app import create_app
from dicom_copilot.core.settings import Settings


def test_health_manifest_and_openapi(client):
    assert client.get("/health").json() == {"status": "ok", "phase": 1, "llm_required": False}
    assert len(client.get("/api/v1/data/sources").json()) == 17
    schema = client.get("/openapi.json").json()
    assert len(schema["paths"]) == 8
    assert schema["paths"]["/api/v1/diagnostics/validate-configuration"]["post"]["requestBody"]
    assert client.get("/health").headers["X-Request-ID"]


@pytest.mark.parametrize("number", range(1, 16))
def test_all_scenarios_and_jobs_are_accessible(client, number):
    listing = client.get("/api/v1/scenarios")
    assert listing.status_code == 200
    assert len(listing.json()) == 15
    response = client.get(f"/api/v1/scenarios/SCN-{number:03}")
    assert response.status_code == 200
    details = response.json()
    assert details["incident"]["synthetic"]
    for job in details["print_jobs"]:
        assert client.get(f"/api/v1/print-jobs/{job['job_id']}").json() == job


def test_diagnostic_endpoints(client, repository):
    config = repository.read_json("diagnostic/configurations/CFG-004.json")
    result = client.post(
        "/api/v1/diagnostics/validate-configuration", json={"configuration": config}
    )
    assert result.status_code == 200
    assert {issue["code"] for issue in result.json()["issues"]} == {"AE_TITLE_MISMATCH"}
    result = client.post(
        "/api/v1/diagnostics/compare-configurations",
        json={"before": {"port": 104}, "after": {"port": 11112}},
    )
    assert result.json()["differences"] == [
        {"field": "/port", "kind": "changed", "before": 104, "after": 11112}
    ]
    result = client.post(
        "/api/v1/diagnostics/analyze-logs", json={"scenario_id": "SCN-015", "job_id": "JOB-015"}
    )
    assert result.status_code == 200
    assert result.json()["error_count"] == 1
    result = client.post(
        "/api/v1/diagnostics/analyze-logs",
        json={"scenario_id": "SCN-015", "job_id": "JOB-015-CT", "log_kind": "dicom"},
    )
    assert result.json()["error_count"] == 0


def test_api_rejects_bad_input(client):
    assert client.get("/api/v1/scenarios/SCN-999").status_code == 404
    assert client.get("/api/v1/print-jobs/JOB-999").status_code == 404
    assert client.get("/api/v1/print-jobs/C:secret").status_code == 422
    assert (
        client.post(
            "/api/v1/diagnostics/analyze-logs", json={"scenario_id": "SCN-001", "path": "C:/secret"}
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/v1/diagnostics/analyze-logs", json={"scenario_id": "SCN-001", "job_id": "JOB-015"}
        ).status_code
        == 400
    )
    assert (
        client.post(
            "/api/v1/diagnostics/validate-configuration", json={"configuration": []}
        ).status_code
        == 422
    )
    response = client.post("/api/v1/diagnostics/compare-configurations", content=b"x" * 262145)
    assert response.status_code == 413


def test_missing_server_data_returns_sanitized_error(tmp_path):
    with TestClient(create_app(Settings(tmp_path))) as client:
        response = client.get("/api/v1/scenarios")
    assert response.status_code == 503
    assert str(tmp_path) not in response.text
