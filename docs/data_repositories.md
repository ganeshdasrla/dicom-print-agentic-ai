# Data repositories and provenance

| Path under data/ | Contents | Consumer |
|---|---|---|
| research/dicom_standards | Reviewed references; directory preparation only | Research |
| research/user_manuals | Authorized manuals; currently empty | Research |
| research/configuration_guides | Authorized versioned guides; currently empty | Research |
| research/conformance_statements | Approved public statements; currently empty | Research |
| diagnostic/application_logs | Synthetic JSONL application events | Diagnostic |
| diagnostic/dicom_logs | Explicitly simulated JSONL communication events | Diagnostic |
| diagnostic/configurations | Raw JSON, including invalid fixtures | Diagnostic |
| diagnostic/dicom_datasets | Metadata-only Film Box; no patient fields or pixels | Diagnostic |
| diagnostic/print_jobs | Synthetic application jobs | Diagnostic |
| incidents/public_issues | Reserved for attributed cases; no fabricated records | Incident |
| incidents/synthetic_incidents | Ground truth, including successful baselines | Evaluation / incident experiments |
| validation | Synthetic peer profile and evidence policy | Diagnostic / Reflection |
| shared | Glossary, scenario index, evidence, generation manifest | All |
| public | Ignored public API metadata snapshots and receipts | Corpus preparation |

Evaluation contracts live in evaluations/datasets; expected answers must stay out of inference inputs.

## Initial collection observations

All 17 sources were checked: eight available, five restricted, four GitHub repository metadata
snapshots collected. Observation timestamps and retrieval dates are in the source manifest.

Restricted: DCMTK documentation index, dcmprscu, dcmprscp, dcmpsprt and Redmine issue index.
An allowed robots policy could not be confirmed. This is a collector-policy restriction, not
proof that people cannot access the pages.

Available for reference: DICOM parts 3/4/6/7, pynetdicom documentation, Philips interoperability
portal and pydicom/pynetdicom public issue indexes. Their content was not downloaded as a corpus.

Collected metadata: DCMTK/dcmtk, pydicom/pydicom, pydicom/pynetdicom, pydicom/pydicom-data.
Only repository names, URLs, default branches, update times and license metadata are stored.
No source code, medical image datasets or incident records were collected.

A null retrieval date means no content retrieval. Checks set last_checked_at instead.
Metadata snapshot dates are not repository revisions or validated defect versions.

## Collection policy

HTTPS allowlists, robots checks for pages, official GitHub APIs, descriptive user agent,
2 MB response limit, configurable timeout and minimum 0.5 second CLI delay bound collection.
Restrictions and redirects are recorded, never bypassed. Rate limits end further requests.

Download permission and a supported adapter are both required. Phase 1 supports repository
metadata only. Future issue ingestion should use official APIs, preserve attribution and usage
conditions, distinguish issues from pull requests, and avoid treating unresolved reports as facts.

SHA-256 filenames prevent duplicate storage. Receipts preserve source/API URL, actual retrieval
time and usage conditions. Repeated runs verify cached checksums; explicit --refresh preserves
old content-addressed snapshots. Public artifacts and detailed collection reports are ignored
by Git; recreate them with the collector.

[NEMA notice](https://dicom.nema.org/medical/dicom/current/output/html/part02.html) and
[GitHub API terms](https://docs.github.com/en/site-policy/github-terms/github-terms-of-service#h-api-terms)
remain applicable. Metadata access does not license full code, manuals, issue text or image data.
Nothing is transmitted to an AI provider.

## Reproducibility and separation

Seed 42, a local random generator, fixed UTC clock, explicit UIDs and deterministic serialization
produce byte-identical fixtures. Different seeds change correlation IDs. Generation writes only
owned synthetic filenames/indexes, leaving public collection intact. Never place real data in
synthetic fixture directories.

DICOM logs state protocol_origin=simulated; no actual protocol stack produced them.
The DICOM file is a metadata fixture, not a complete storage image or wire trace.
Raw configuration JSON deliberately preserves invalid cases.
