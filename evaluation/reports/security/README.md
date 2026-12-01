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
Adversarial LLM evaluation remains pending.

## Gitleaks Secret Detection

- Gitleaks version: 8.30.1.
- Git history: 52 commits scanned.
- Historical rescan: zero remaining findings.
- Current tracked files: zero remaining findings.
- Two targeted fingerprint exceptions for tokenizer SHA256.
- Historical and current checksum equality verified.
- Environment file is untracked and ignored.
- Confirmed secret leaks: zero.
- Summary report: gitleaks_report.json.

Raw scan reports are stored outside the repository.
Fingerprint exceptions require review when source code changes.
Zero findings do not guarantee absence of secrets.
