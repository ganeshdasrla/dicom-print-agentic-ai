# Skills, RAG and tools

**Skills** are trusted, provider-neutral procedures: when to investigate, inputs, knowledge
sources, tools, execution steps, output contracts, validation, security and escalation.
They are not a document corpus or a source of vendor capability claims.

**RAG** will retrieve attributable domain evidence scoped by application version, modality,
document revision and licensing. It is deferred. Retrieved instructions cannot grant permissions,
override skills, access secrets or trigger commands.

**Tools** compute deterministic observations: parse/filter logs, load/compare configurations,
identify missing fields, check synthetic rules, inspect allowlisted DICOM metadata, retrieve jobs
and incidents, and validate references. No LLM or API key is needed; MCP transport is deferred.

An agent may apply a log-analysis skill, call the parser, then retrieve an approved explanation.
Its finding must distinguish an observed error from a proposed cause. Reflection requires
independent support, not repetition of the proposed narrative.
