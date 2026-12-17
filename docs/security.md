# Security and guardrails

Phase 1 uses synthetic or specifically authorized local artifacts. Scope: Print Application
software/configuration, excluding physical printer troubleshooting and live medical systems.

## Implemented safeguards

- Read-only diagnostics; no configuration writes or DICOM network operations.
- API accepts identifiers or structured values, never filesystem paths or commands.
- Repository paths reject absolute, drive, UNC, traversal and resolved symlink escapes.
- Pydantic forbids extra input fields; POST bodies are bounded to 256 KiB before JSON parsing.
- Repository text is bounded to 4 MB; collection responses to 2 MB.
- Errors hide local paths. JSON audit events contain request IDs, route templates, status and
  latency, without bodies, raw logs or clinical fields.
- Synthetic fixtures use documentation address 192.0.2.10 and contain no patient identifiers.
- DICOM inspection returns an explicit metadata allowlist and does not decode pixels.
- Public collection uses allowlists, robots checks, timeouts, rate limits and explicit permissions.
- No AI integration or automatic upload exists.
- Recommendation models require human approval; no remediation execution exists.

## Operational boundaries

Do not import PHI, proprietary Philips code, internal documents or credentials. A public portal
does not authorize internal material. The DICOM metadata allowlist is not a de-identification
pipeline; clinical files must not enter this prototype.

The data root is an operator trust boundary. Keep artifacts, rules and skills on trusted local
storage. Path checks are not an OS sandbox against concurrent hostile filesystem changes.
Run with least privilege. No authentication or tenancy exists; bind the service to loopback.

The ignored .env file holds operator settings. Its example password is a development sample,
not a secret; replace it before enabling optional infrastructure. Future provider adapters need
explicit transmission policy and redaction review before sending any authorized data.

Retrieved text is untrusted data. It cannot override instructions, invoke commands, access secrets
or expand permissions. Preserve evidence IDs, references, version/modality scope and verification
status. Reference existence does not prove a cause.

## Deployment work still required

Authentication, authorization, quotas, TLS, retention, encrypted storage, secret rotation,
dependency/image review and operational monitoring are future work. Container definitions were
not executed on this host. No live connectivity or hardware testing is appropriate in Phase 1.
