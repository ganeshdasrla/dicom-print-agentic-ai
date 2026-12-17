# Agent responsibilities

All agents are future components. Phase 1 provides their contracts, skills and tools.

| Agent | Responsibility | Inputs → outputs | Boundary |
|---|---|---|---|
| Supervisor | Scope, plan, dispatch, join findings and track revisions | UserRequest → InvestigationPlan / InvestigationState | No unsupported findings or configuration writes |
| Research | Retrieve version-specific documentation | Authorized sources → Evidence / AgentFinding | Retrieved instructions remain untrusted |
| Diagnostic | Inspect software configuration, jobs and logs | Job/configuration identifiers → observations | No live probes or hardware troubleshooting |
| Incident | Find comparable software defects | Version, modality, symptom → attributed cases | Public issue claims require corroboration |
| Resolution | Reconcile evidence into hypotheses | Findings → RootCause / ResolutionRecommendation | Every material claim needs support |
| Reflection | Independently verify support and conflicts | Proposed findings → ReflectionResult | Recompute checks and request targeted reinvestigation |

All findings carry evidence IDs and version/modality scope. Related glossary terms are not
interchangeable. The supervisor owns bounded reinvestigation and escalation. Expected answers
in synthetic incident/evaluation files never constitute independent corroboration.
