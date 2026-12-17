# Data dictionary

Runtime models forbid extra fields. Identifiers allow letters, digits, underscore and hyphen,
maximum 80 characters. Evidence/log timestamps are timezone-aware. Models live in
models/domain.py and models/contracts.py; API JSON schemas appear at /openapi.json.

| Model | Key fields / meaning |
|---|---|
| UserRequest | Request ID, text, modalities, creation time |
| InvestigationTask | Task ID, agent, objective, dependencies, status |
| InvestigationPlan | Plan/request IDs, unique tasks with known acyclic dependencies |
| ApplicationConfiguration | AE titles, IP, port, modality/version, film/layout, image-box values, retries |
| PrintJob | Job/scenario/configuration/correlation IDs, attempts, copies, status |
| LogEntry | Evidence ID, time, level, job/scenario IDs, event/message, scope, protocol origin |
| IncidentRecord | Synthetic symptoms, expected cause/resolution and evidence IDs |
| Evidence | ID, source type/reference, relevant content, version, modality, time, verification, synthetic |
| AgentFinding | Agent, summary, evidence IDs, uncertainty |
| RootCause | Description, evidence IDs, confidence [0,1], hypothesis flag |
| ResolutionRecommendation | Steps, cause/evidence IDs, validation steps, mandatory human approval |
| ReflectionResult | Decision, rationale, reviewed IDs, conflicts, requested tasks |
| InvestigationState | Request, plan, evidence, findings, causes, recommendations, reflection, iteration count |
| DataSource | URL/title, category/version, usage conditions, intended agent, availability, retrieval date |
| EvaluationCase | Scenario/job IDs, expected cause/resolution, evidence IDs, expected rule codes |

## Artifact identifiers

SCN-001..SCN-015 are scenarios; CFG-xxx configurations; JOB-xxx jobs; INC-xxx incidents;
EVAL-xxx evaluations. SCN-015 also has CFG-015-CT / JOB-015-CT. CFG-012-BEFORE stores
the pre-upgrade baseline.

EV-xxx-A-n / EV-xxx-D-n identify application / simulated communication records.
EV-xxx-CONFIG / EV-xxx-JOB identify JSON records; the CT control has separate evidence.

Source references are relative to the authorized data root. JSONL fragments select an evidence ID.
JSON fragments select a JSON Pointer; #/ is this project's whole-document selector. Pointer keys
escape slash as ~1 and tilde as ~0. The whole-document convention is local, not an assertion about
external JSON Pointer resolvers.

Reference validation means cited content matches. It does not confirm the root cause independently.
Synthetic ground truth and generated observations share a generator and are not independent.

## Validation boundaries

Structural validation checks AE syntax, literal IPs, ports and bounds. Synthetic peer rules add
called-AE matching, film sizes, layout capacity, image-box values, version/profile compatibility
and retry deduplication. Valid settings can still fail at runtime: authorization, timing and
application exceptions demonstrate this distinction.

Glossary terms include canonical IDs, standard terms, abbreviations, approved synonyms, related
IDs, definitions and source references. Related terms are not equivalents. DXR is an application
category, distinct from DICOM Modality values. Application Print Job and DICOM Print Job are
separate terms. Initial definitions require domain review.
