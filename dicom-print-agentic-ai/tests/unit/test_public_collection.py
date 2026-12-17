import json

import httpx

from dicom_copilot.repositories.public_collection import PublicDataCollector


def source(repository, identifier="pydicom-repository"):
    return next(item for item in repository.sources() if item.source_id == identifier).model_copy(
        deep=True
    )


def test_metadata_download_is_cached_and_attributed(repository, tmp_path):
    requests = []

    def respond(request):
        requests.append(request)
        return httpx.Response(
            200,
            json={
                "full_name": "pydicom/pydicom",
                "html_url": "https://github.com/pydicom/pydicom",
                "default_branch": "main",
                "updated_at": "2026-01-01T00:00:00Z",
                "license": {"spdx_id": "MIT"},
                "must_not_store": "private content",
            },
        )

    with httpx.Client(transport=httpx.MockTransport(respond)) as client:
        collector = PublicDataCollector(client, tmp_path, delay=0)
        item = source(repository)
        first = collector.collect(item, download=True)
        second = collector.collect(item, download=True)
    assert first["downloaded"] is True
    assert second["cached"] is True
    assert [request.method for request in requests] == ["HEAD", "GET", "HEAD"]
    assert item.retrieval_date is not None
    assert (tmp_path / first["artifact"]).is_file()
    assert "must_not_store" not in (tmp_path / first["artifact"]).read_text()
    receipt = json.loads((tmp_path / "public/pydicom-repository/receipt.json").read_text())
    assert receipt["source_url"] == str(item.url)
    assert receipt["sha256"] == first["sha256"]


def test_content_requires_explicit_permission(repository, tmp_path):
    def respond(request):
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        assert request.method == "HEAD"
        return httpx.Response(200)

    with httpx.Client(transport=httpx.MockTransport(respond)) as client:
        item = source(repository, "dicom-ps3")
        result = PublicDataCollector(client, tmp_path, delay=0).collect(item, download=True)
    assert result["status"] == "available"
    assert not result["downloaded"]
    assert item.retrieval_date is None
    assert not list(tmp_path.rglob("*.json"))


def test_robots_redirects_and_network_failures(repository, tmp_path):
    def deny(request):
        return httpx.Response(200, text="User-agent: *\nDisallow: /")

    with httpx.Client(transport=httpx.MockTransport(deny)) as client:
        result = PublicDataCollector(client, tmp_path, delay=0).collect(
            source(repository, "dicom-ps3")
        )
    assert result["status"] == "restricted"

    def redirect(request):
        return httpx.Response(302, headers={"location": "https://example.org"})

    with httpx.Client(transport=httpx.MockTransport(redirect)) as client:
        result = PublicDataCollector(client, tmp_path, delay=0).collect(source(repository))
    assert result["status"] == "restricted"

    def fail(request):
        raise httpx.ConnectError("offline", request=request)

    with httpx.Client(transport=httpx.MockTransport(fail)) as client:
        result = PublicDataCollector(client, tmp_path, delay=0).collect(source(repository))
    assert result["status"] == "unavailable"
    assert not result["downloaded"]


def test_rate_limit_stops_further_sources(repository, tmp_path):
    calls = []

    def respond(request):
        calls.append(request)
        return httpx.Response(429, headers={"retry-after": "60"})

    with httpx.Client(transport=httpx.MockTransport(respond)) as client:
        collector = PublicDataCollector(client, tmp_path, delay=0)
        assert collector.collect(source(repository))["status"] == "restricted"
        assert collector.collect(source(repository, "dcmtk-repository"))["status"] == "restricted"
    assert len(calls) == 1


def test_disallowed_host_is_never_contacted(repository, tmp_path):
    def fail(request):
        raise AssertionError("No request should occur")

    item = source(repository).model_copy(update={"url": "https://127.0.0.1/private"})
    with httpx.Client(transport=httpx.MockTransport(fail)) as client:
        result = PublicDataCollector(client, tmp_path, delay=0).collect(item, download=True)
    assert result["status"] == "restricted"


def test_exhausted_quota_prevents_get_after_head(repository, tmp_path):
    calls = []

    def respond(request):
        calls.append(request)
        return httpx.Response(200, headers={"x-ratelimit-remaining": "0"})

    with httpx.Client(transport=httpx.MockTransport(respond)) as client:
        result = PublicDataCollector(client, tmp_path, delay=0).collect(
            source(repository), download=True
        )
    assert result["status"] == "restricted"
    assert not result["downloaded"]
    assert [request.method for request in calls] == ["HEAD"]
