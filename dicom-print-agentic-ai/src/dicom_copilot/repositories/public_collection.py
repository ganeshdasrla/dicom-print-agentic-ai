"""Conservative public-source probing and allowlisted metadata collection."""

import hashlib
import json
import time
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

import httpx

from dicom_copilot.core.serialization import dump_json as dump
from dicom_copilot.models.domain import DataSource

USER_AGENT = "DICOMCopilotResearch/0.1 (public-source-metadata; no patient data)"
ALLOWED_HOSTS = {
    "dicom.nema.org",
    "support.dcmtk.org",
    "pydicom.github.io",
    "www.philips.co.uk",
    "github.com",
}
ALLOWED_REPOSITORIES = {
    "DCMTK/dcmtk",
    "pydicom/pydicom",
    "pydicom/pynetdicom",
    "pydicom/pydicom-data",
}
MAX_BYTES = 2_000_000


class PublicDataCollector:
    def __init__(self, client: httpx.Client, data_root: Path, *, delay: float = 1.0):
        self.client = client
        self.data_root = data_root
        self.delay = max(0.0, delay)
        self.robots: dict[str, bool | RobotFileParser] = {}
        self.rate_limited = False

    def _request(
        self, method: str, url: str, headers: dict | None = None
    ) -> tuple[int, dict, bytes]:
        if self.rate_limited:
            raise ValueError("Rate limit reached; retry later")
        time.sleep(self.delay)
        with self.client.stream(
            method, url, headers=headers or {}, follow_redirects=False
        ) as response:
            body = bytearray()
            if method != "HEAD":
                for chunk in response.iter_bytes():
                    body.extend(chunk)
                    if len(body) > MAX_BYTES:
                        raise ValueError("Response exceeds collection size limit")
            if response.status_code == 429 or response.headers.get("x-ratelimit-remaining") == "0":
                self.rate_limited = True
            return response.status_code, dict(response.headers), bytes(body)

    def _robots_allow(self, url: str) -> bool:
        parsed = urlsplit(url)
        origin = f"{parsed.scheme}://{parsed.netloc}"
        if origin not in self.robots:
            code, _, body = self._request("GET", origin + "/robots.txt")
            if code == 404:
                self.robots[origin] = True
            elif code == 200:
                parser = RobotFileParser()
                parser.parse(body.decode("utf-8", errors="replace").splitlines())
                self.robots[origin] = parser
            else:
                self.robots[origin] = False
        policy = self.robots[origin]
        return policy if isinstance(policy, bool) else policy.can_fetch(USER_AGENT, url)

    def collect(self, source: DataSource, *, download: bool = False, refresh: bool = False) -> dict:
        observed = datetime.now(UTC)
        source.last_checked_at = observed
        result = {
            "source_id": source.source_id,
            "observed_at": observed.isoformat(),
            "source_url": str(source.url),
            "downloaded": False,
            "cached": False,
        }
        try:
            parsed = urlsplit(str(source.url))
            if parsed.scheme != "https" or parsed.hostname not in ALLOWED_HOSTS:
                raise ValueError("Source URL is outside the HTTPS allowlist")
            if parsed.username or parsed.password or parsed.port not in (None, 443):
                raise ValueError("Source URL contains prohibited authority")
            if self.rate_limited:
                source.status = "restricted"
                result["reason"] = "Rate limit encountered; retry this run later"
            elif source.collection_mode == "github_api":
                repository = parsed.path.strip("/")
                if parsed.hostname != "github.com" or repository not in ALLOWED_REPOSITORIES:
                    raise ValueError("Repository not allowlisted")
                api = f"https://api.github.com/repos/{repository}"
                headers = {
                    "Accept": "application/vnd.github+json",
                    "X-GitHub-Api-Version": "2022-11-28",
                }
                code, _, _ = self._request("HEAD", api, headers)
                self._set_availability(source, code, result)
                receipt = self.data_root / "public" / source.source_id / "receipt.json"
                if source.status == "available" and download and source.download_permitted:
                    if receipt.is_file() and not refresh:
                        cached = json.loads(receipt.read_text(encoding="utf-8"))
                        digest = cached["sha256"]
                        if len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
                            raise ValueError("Invalid cached digest")
                        artifact = receipt.parent / f"{digest}.json"
                        if hashlib.sha256(artifact.read_bytes()).hexdigest() != digest:
                            raise ValueError("Cached artifact checksum mismatch; use --refresh")
                        source.status = "collected"
                        source.retrieval_date = datetime.fromisoformat(
                            cached["retrieved_at"]
                        ).date()
                        result.update(
                            cached=True, artifact=str(artifact.relative_to(self.data_root))
                        )
                    else:
                        code, _, body = self._request("GET", api, headers)
                        self._set_availability(source, code, result)
                        if source.status == "available":
                            raw = json.loads(body)
                            if (
                                not isinstance(raw, dict)
                                or raw.get("full_name", "").lower() != repository.lower()
                            ):
                                raise ValueError("Unexpected repository API response")
                            # No source code, issue bodies, user profiles or medical image assets.
                            value = {
                                key: raw.get(key)
                                for key in [
                                    "full_name",
                                    "html_url",
                                    "default_branch",
                                    "updated_at",
                                    "license",
                                ]
                            }
                            encoded = (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()
                            digest = hashlib.sha256(encoded).hexdigest()
                            artifact = receipt.parent / f"{digest}.json"
                            artifact.parent.mkdir(parents=True, exist_ok=True)
                            if not artifact.exists():
                                artifact.write_bytes(encoded)
                            dump(
                                receipt,
                                {
                                    "source_id": source.source_id,
                                    "source_url": str(source.url),
                                    "api_url": api,
                                    "retrieved_at": observed.isoformat(),
                                    "sha256": digest,
                                    "usage_conditions": source.usage_conditions,
                                    "scope": (
                                        "repository metadata only; "
                                        "not a document or incident corpus"
                                    ),
                                },
                            )
                            source.status = "collected"
                            source.retrieval_date = observed.date()
                            source.version = (
                                f"Repository metadata snapshot {observed.date().isoformat()}"
                            )
                            result.update(
                                downloaded=True,
                                sha256=digest,
                                artifact=str(artifact.relative_to(self.data_root)),
                            )
            elif not self._robots_allow(str(source.url)):
                source.status = "restricted"
                result["reason"] = "Robots policy disallows access or could not be confirmed"
            else:
                code, _, _ = self._request("HEAD", str(source.url))
                self._set_availability(source, code, result)
                if source.status == "available":
                    result["reason"] = "Availability only; content download requires usage review"
        except httpx.HTTPError as exc:
            source.status = "unavailable"
            result["reason"] = f"Network error: {type(exc).__name__}"
        except (OSError, ValueError, KeyError, TypeError) as exc:
            source.status = "restricted"
            result["reason"] = f"Collection refused: {type(exc).__name__}"
        source.notes = result.get("reason", "Metadata collection only; retain source usage terms")
        result["status"] = source.status
        return result

    @staticmethod
    def _set_availability(source: DataSource, code: int, result: dict) -> None:
        result["http_status"] = code
        if 200 <= code < 300:
            source.status = "available"
        elif code in {401, 403, 405, 429, 451} or 300 <= code < 400:
            source.status = "restricted"
            result["reason"] = f"HTTP {code}; redirects and restrictions require review"
        else:
            source.status = "unavailable"
            result["reason"] = f"HTTP {code}"
