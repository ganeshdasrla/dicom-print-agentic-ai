# Development roadmap

## Phase 1 — foundation

Implemented: contracts, tools, repository, API, 15 scenarios, linked evaluations, source
preparation, glossary, skills, diagrams, PowerShell setup, container definitions, CI and tests.
No LLM, retrieval pipeline, multi-agent execution or frontend exists.

## Phase 2 — requires separate authorization

1. Add OpenAI-compatible and optional Ollama adapters behind LLMProvider, with operator-managed
   secrets, timeouts, response limits and explicit provider-transmission policy.
2. Introduce structured outputs and a baseline evidence-citing AI log analyzer.
3. Keep expected answers and synthetic incident ground truth out of inference context.
4. Evaluate citation validity, unsupported claims, cause accuracy and abstention by modality/version.
   Compare against deterministic rules and track model/version, latency and costs.
5. Review/redact any future authorized input before provider calls; external transmission requires
   explicit opt-in. Test adversarial retrieved content and prompt injection.
6. Preserve offline deterministic diagnostics.

## Later work — not implemented or scheduled

Licensed document ingestion and hybrid retrieval; version-scoped Qdrant collections; PostgreSQL
migrations; incident provenance review; bounded LangGraph orchestration; independent reflection;
MCP adapters over existing tools; human feedback and expanded evaluation.

Before enterprise deployment add authentication, authorization, tenant isolation, retention policy,
encrypted storage, monitoring, dependency/image review, backup and restore. Any future configuration
write requires explicit human approval and an authorized change workflow. Live medical systems
remain outside the current scope.
