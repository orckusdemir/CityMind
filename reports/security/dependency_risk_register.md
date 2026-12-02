# CITYMIND Dependency Security Risk Register

Assessment date: 2026-12-02

## Assessment scope

- Scanner: pip-audit 2.10.1
- Dependencies inspected: 162
- Affected packages: 1
- Reported findings: 5
- Unique vulnerabilities: 4
- Skipped packages: none reported

## RISK-001: ChromaDB vulnerabilities

Affected dependency: chromadb 1.5.9

| Vulnerability | CVE | Status |
|---|---|---|
| PYSEC-2026-311 | CVE-2026-45829 | Open |
| PYSEC-2026-3814 | CVE-2026-45833 | Open |
| PYSEC-2026-3815 | CVE-2026-45831 | Open |
| PYSEC-2026-3813 | CVE-2026-45830 | Open |

The scanner reports no available fixed versions.

## Existing architectural controls

- Embedded PersistentClient architecture.
- No ChromaDB HTTP client or server configuration
  identified in the inspected tracked source.
- Explicit local semantic embeddings.
- Semantic collection compatibility validation.
- Embedding dimension and numeric validation.
- SQLite remains the primary incident data store.
- ChromaDB acts as a secondary searchable index.

## Additional hardening

- Disable automatic embeddings in the numeric
  incident vector collection.

## Required deployment controls

- Do not expose a public ChromaDB server.
- Restrict access to persistent vector storage.
- Do not accept untrusted collection configurations.
- Do not import untrusted vector database snapshots.
- Run the application with least privilege.
- Reassess dependency advisories before deployment.

## Residual risk

Embedded usage may reduce exposure but does not
establish that the vulnerabilities are unreachable.

The affected dependency remains vulnerable according
to the scanner. Architectural controls are not a
substitute for a verified security patch.

## Release decision

Local development: permitted with trusted data.

Public production deployment: blocked pending
verified remediation or replacement of the affected
dependency.

Risk acceptance: not granted.

## Remediation plan

1. Monitor official security advisories.
2. Evaluate patched versions when available.
3. Verify dependency compatibility.
4. Repeat dependency vulnerability scanning.
5. Evaluate an alternative vector backend if no
   suitable remediation becomes available.
