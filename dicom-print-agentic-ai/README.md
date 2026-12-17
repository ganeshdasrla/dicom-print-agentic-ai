# Agentic AI Copilot for DICOM Print Application

Phase 1: an offline foundation for **Print Application software and configuration**
diagnostics across MR, CT and DXR. No paid API key, frontend or live medical system is needed.

Implemented: 16 shared domain models, typed diagnostic contracts, a read-only local repository,
eight FastAPI endpoints, deterministic diagnostics, 15 reproducible scenarios, a domain glossary,
six provider-neutral skills, a public-source manifest and collector, integrity checks and tests.

## Windows / PowerShell setup

Open this directory as the repository root. Python 3.12 is the tested baseline.
Install [uv](https://docs.astral.sh/uv/getting-started/installation/) if needed, then:

~~~powershell
uv sync --frozen --extra dev --python 3.12
.\.venv\Scripts\python.exe scripts\generate_synthetic_data.py --seed 42
.\.venv\Scripts\python.exe scripts\validate_data.py
.\.venv\Scripts\python.exe -m uvicorn dicom_copilot.api.app:app --host 127.0.0.1 --port 8000
~~~

The supplied workspace already contains a Python 3.12 virtual environment and generated data.
The last command starts it without activation or PowerShell execution-policy changes.
Open http://127.0.0.1:8000/docs for interactive API documentation.

Alternatively, with your own Python 3.12 installation:

~~~powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
~~~

The pip alternative uses compatible version ranges; uv uses exact versions and hashes from
uv.lock. No AI frameworks are installed. The optional simulation extra contains pynetdicom;
Phase 1 generates simulated logs without invoking a protocol implementation.

## Try the API

~~~powershell
Invoke-RestMethod http://127.0.0.1:8000/health
Invoke-RestMethod http://127.0.0.1:8000/api/v1/scenarios/SCN-015

$body = @{ scenario_id = "SCN-015"; job_id = "JOB-015" } | ConvertTo-Json
Invoke-RestMethod -Method Post -ContentType "application/json" -Body $body -Uri http://127.0.0.1:8000/api/v1/diagnostics/analyze-logs

$config = Get-Content data/diagnostic/configurations/CFG-004.json -Raw | ConvertFrom-Json
$body = @{ configuration = $config } | ConvertTo-Json -Depth 10
Invoke-RestMethod -Method Post -ContentType "application/json" -Body $body -Uri http://127.0.0.1:8000/api/v1/diagnostics/validate-configuration

$body = @{ before = @{ remote_port = 104 }; after = @{ remote_port = 11112 } } | ConvertTo-Json -Depth 10
Invoke-RestMethod -Method Post -ContentType "application/json" -Body $body -Uri http://127.0.0.1:8000/api/v1/diagnostics/compare-configurations
~~~

| Method | Route | Input / result |
|---|---|---|
| GET | /health | Liveness, phase and LLM requirement |
| GET | /api/v1/data/sources | Public source manifest |
| GET | /api/v1/scenarios | 15 synthetic scenario summaries |
| GET | /api/v1/scenarios/{scenario_id} | Configurations, jobs, incident and evidence |
| GET | /api/v1/print-jobs/{job_id} | Print job metadata |
| POST | /api/v1/diagnostics/analyze-logs | Scenario ID, optional job ID, application/dicom log kind |
| POST | /api/v1/diagnostics/validate-configuration | Configuration object; returns profile issues |
| POST | /api/v1/diagnostics/compare-configurations | Before/after objects; JSON-pointer differences |

Invalid inputs return 422; unknown records 404; job/scenario mismatch or invalid stored logs 400;
oversized POST bodies 413; unavailable/corrupt repository data 503.
Invalid configuration fixtures remain raw JSON so validation can explain defects.
Inputs never accept filesystem paths or commands. Health is liveness, not corpus readiness.

## Verification

~~~powershell
.\.venv\Scripts\ruff.exe check .
.\.venv\Scripts\ruff.exe format --check .
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe scripts\validate_data.py
~~~

Tests cover scenario rules, model constraints, API behavior, evidence links, path restrictions,
collection controls and byte reproducibility. A symlink test may skip on Windows without symlink
creation privilege. GitHub Actions checks Windows and Linux. Publish this directory itself as the
Git repository root so its .github/workflows/ci.yml is discovered.

## Public-source preparation

~~~powershell
# Availability checks only:
.\.venv\Scripts\python.exe scripts\collect_public_data.py
# Also collect permitted GitHub repository metadata snapshots:
.\.venv\Scripts\python.exe scripts\collect_public_data.py --download
# Reuse verified cache by default; refresh explicitly:
.\.venv\Scripts\python.exe scripts\collect_public_data.py --download --refresh --source-id pydicom-repository
~~~

The 17-entry manifest retains URLs, titles, versions, usage conditions, intended agents and actual
observation/retrieval dates. Collection uses bounded responses, HTTPS allowlists, robots checks,
official GitHub APIs, timeouts, throttling and content hashes. Redirects and unconfirmed usage
conditions are reported for review. Network failures do not block synthetic development.
Public artifacts and the generated collection report are ignored by Git. Nothing is sent to an LLM.

The initial run collected **four repository metadata snapshots**: DCMTK/dcmtk, pydicom/pydicom,
pydicom/pynetdicom and pydicom/pydicom-data. Eight other sources were available; five were
restricted. No standards, manuals, issue bodies, incident records or medical image datasets were
downloaded. See [data repositories](docs/data_repositories.md).

## Configuration and optional containers

DICOM_COPILOT_DATA_ROOT defaults to this checkout's data directory, independently of the current
working directory. It is an operator environment variable, never an API input. The application
does not automatically load .env; that file configures Compose only.

~~~powershell
$env:DICOM_COPILOT_DATA_ROOT = (Resolve-Path .\data).Path
# Docker Desktop is optional; API has no database dependency:
docker compose up --build api
# Future infrastructure only, behind an explicit profile:
Copy-Item .env.example .env
# Edit the local development database password before starting infrastructure.
docker compose --profile infrastructure up -d postgres qdrant
~~~

Ports bind to loopback. No ORM, migrations, vector collections or embeddings exist.
Container definitions are supplied; Docker was unavailable for local execution.

## Design and boundaries

Domain and tools have no LLM dependency. Repository and provider protocols reserve extension
points. Future agent, RAG, workflow and MCP packages contain package markers, not dummy agents.
The [architecture](docs/architecture.md) includes six diagrams and phase boundaries.

Fixtures contain 15 application logs, 15 simulated DICOM logs, 17 configurations (including an
upgrade baseline and CT control), 16 jobs, 15 synthetic incidents, 79 evidence items, 15 evaluation
cases and one metadata-only DICOM Film Box. Fixed seed and clock make generated bytes reproducible.
These are application fixtures, not clinical evidence or device conformance validation.

Read [security](docs/security.md), [data dictionary](docs/data_dictionary.md),
[skills vs RAG](docs/skills_vs_rag.md), [agent responsibilities](docs/agent_responsibilities.md)
and [roadmap](docs/development_roadmap.md).

Phase 2 requires separate authorization: provider adapters, structured model outputs and a
baseline evidence-citing AI log analyzer evaluated against this corpus.
