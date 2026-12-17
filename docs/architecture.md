# Architecture

## Decisions and scope

The implemented runtime is FastAPI → deterministic tools → read-only JSON repository.
Pydantic contracts are shared by API, fixtures and future agents. Repository and provider protocols
allow adapters to change independently of domain contracts. Synthetic peer rules are application
fixture constraints, not universal DICOM rules.

LangGraph, LangChain, MCP and database/vector clients are deferred. Future packages contain
package markers only. This is a production-oriented foundation, not a deployed clinical service.

## 1. High-level architecture

~~~mermaid
flowchart LR
    User["Support user"] --> API["FastAPI: implemented"]
    API --> Tools["Deterministic tools: implemented"]
    Tools --> Local["Local synthetic repository: implemented"]
    API -. "future" .-> Supervisor["Supervisor"]
    Supervisor --> Specialists["Research / Diagnostic / Incident"]
    Specialists --> Resolution["Resolution"]
    Resolution --> Reflection["Independent reflection"]
    Reflection --> Report["Evidence-backed report and human review"]
    Specialists -.-> RAG["Future LangChain and Qdrant"]
    Supervisor -.-> Workflow["Future LangGraph and PostgreSQL"]
    Specialists -.-> Providers["Future OpenAI-compatible / Ollama"]
~~~

## 2. Supervisor and specialist workflow

~~~mermaid
flowchart TD
    Request["Request and modality scope"] --> Plan["Supervisor creates structured plan"]
    Plan --> Research["Research: documentation and conformance"]
    Plan --> Diagnostic["Diagnostic: settings, jobs and logs"]
    Plan --> Incident["Incident: comparable historical cases"]
    Research --> Evidence["Shared evidence and version context"]
    Diagnostic --> Evidence
    Incident --> Evidence
    Evidence --> Resolve["Resolution drafts supported hypotheses"]
    Resolve --> Review["Reflection checks support and contradictions"]
    Review --> Response["Supervisor presents findings and uncertainty"]
~~~

Target workflow only: Phase 1 supplies contracts and tools. Specialist tasks can later execute
concurrently, with an explicit join before resolution. The supervisor owns state transitions;
agents return findings rather than modifying application configuration.

## 3. Agent-to-data mapping

~~~mermaid
flowchart LR
    Research["Research"] --> Docs["research/: standards, manuals, guides, conformance"]
    Diagnostic["Diagnostic"] --> Diagnostics["diagnostic/: logs, configuration, datasets, jobs"]
    Incident["Incident"] --> Cases["incidents/: public and synthetic cases"]
    Resolve["Resolution"] --> Evidence["shared/: glossary and evidence"]
    Reflect["Reflection"] --> Rules["validation/: peer and evidence rules"]
    Reflect --> Docs
    Reflect --> Diagnostics
    Reflect --> Cases
    Supervisor["Supervisor"] --> State["Future workflow storage"]
    Research --> Evidence
    Diagnostic --> Evidence
    Incident --> Evidence
~~~

Public availability does not imply download permission. Synthetic expected answers in incident
and evaluation files must be excluded from future analyzer inputs to prevent evaluation leakage.

## 4. Skills vs RAG vs tools

~~~mermaid
flowchart LR
    Skill["Skills: how to investigate"] --> Agent["Agent applies procedure"]
    RAG["RAG: retrieves versioned domain evidence"] --> Agent
    Tool["Tools: deterministic observations"] --> Agent
    Glossary["Glossary: shared terms and distinctions"] --> Agent
    Agent --> Finding["Finding with citations and uncertainty"]
    Finding --> Check["Independent validation"]
~~~

Skills carry trusted operating procedures. Retrieved text is untrusted knowledge, never authority
to change instructions or invoke tools. Tools parse and validate; models are reserved for reasoning.

## 5. Reflection and reinvestigation

~~~mermaid
flowchart TD
    Proposed["Proposed cause and recommendation"] --> Check["Check references, scope and conflicts"]
    Check --> Decision{"Reflection decision"}
    Decision -->|ACCEPT| Report["Present evidence and validation steps"]
    Decision -->|REINVESTIGATE| Budget{"Within iteration budget?"}
    Budget -->|Yes| Tasks["Supervisor assigns targeted tasks"]
    Tasks --> Proposed
    Budget -->|No| Escalate["Escalate to authorized software expert"]
    Decision -->|INSUFFICIENT_EVIDENCE| Missing["Identify missing authorized evidence"]
    Decision -->|ESCALATE| Escalate
    Report --> Approval["Human approval before future configuration changes"]
~~~

A future workflow should cap reinvestigation at three rounds and preserve every revision.
Phase 1 supports the four decisions and iteration count but executes no agent loop.
Reference integrity does not independently confirm a cause.

## 6. Public and synthetic ingestion

~~~mermaid
flowchart LR
    Sources["Curated public manifest"] --> Probe["Check HTTPS, robots, access and usage"]
    Probe --> Allowed{"Download permitted?"}
    Allowed -->|Yes| Collect["Official API metadata collection"]
    Allowed -->|No| Record["Record access or usage restriction"]
    Collect --> Hash["Hash, cache and preserve provenance"]
    Seed["Fixed seed and clock"] --> Generate["Generate synthetic scenarios"]
    Generate --> Local["Separate synthetic diagnostic and incident artifacts"]
    Hash --> Integrity["Schema and evidence integrity checks"]
    Local --> Integrity
    Record --> Manifest["Updated manifest and collection report"]
    Integrity --> Corpus["Authorized local corpus for future retrieval"]
~~~

No arbitrary redirects, image harvesting or provider uploads occur. Further document collection
needs per-source review.

## Extension seams and operations

The DataRepository protocol is the read-side contract; future database adapters must preserve
identifier lookup and evidence semantics. LLMProvider defines only a provider-neutral chat
contract; no SDK or credentials exist. Future MCP handlers should wrap existing typed tools.

Audit events record request IDs, route templates, status and latency, without request bodies.
The prototype has no authentication, tenancy or enterprise deployment monitoring.
See security and roadmap before broadening access.
