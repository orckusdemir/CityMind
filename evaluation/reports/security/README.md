# CITYMIND Security Assessment

## Verified Results

- Bandit: 5171 lines scanned, no findings.
- Main environment pip upgraded from 24.0 to 26.3.
- Ragas and DiskCache removed from the main environment.
- Ragas evaluation environment pip upgraded to 26.3.
- Post-isolation regression: 992 passed, 9 warnings.
- Main environment findings reduced from 11 to 4 unique IDs.

## Remaining Risks

### ChromaDB 1.5.9

- PYSEC-2026-311
- PYSEC-2026-3813
- PYSEC-2026-3814
- PYSEC-2026-3815

Status: Open. No fix versions listed in the audit.

Deployment restrictions:
- Use local PersistentClient only.
- Do not expose a ChromaDB server publicly.
- Do not enable untrusted remote embedding code.
- Do not use the current configuration for multi-tenant workloads.

### DiskCache 5.6.3

- PYSEC-2026-2447

Status: Open in the separate Ragas environment.
Use only trusted evaluation data and private cache directories.
Never load externally supplied cache files.

Virtual environment separation is not a security sandbox.

## Scope and Limitations

The audits cover the main and Ragas environments.
DeepEval and security tooling environments are not covered.
Passing tests do not establish complete security.
Remaining vulnerabilities require reassessment before deployment.
Gitleaks and adversarial LLM evaluation remain pending.
