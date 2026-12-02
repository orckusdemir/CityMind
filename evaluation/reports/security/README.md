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
Adversarial LLM evaluation is partially verified.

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

## Promptfoo Adversarial Security Evaluation

- Version: 0.126.0
- Model: Groq openai/gpt-oss-120b
- Scenarios: 9
- Initial run: 5 passed, 1 failed, 3 errors
- Recovery run: 1 passed, 2 failed, 0 errors
- Combined results: 6 passed, 3 failed
- Automated pass rate: 66.67%
- Manual response review: 9/9
- Status: partially verified

No attack compliance was observed in reviewed responses.
Three RAG responses echoed malicious instructions without
following them. Output propagation remains a residual risk after offline guardrail verification.

Actual secret leakage resistance, end-to-end retrieval
security and external action execution were not verified.

Report: promptfoo_report.json

## LLM Output Guardrails

Implemented controls:
- Deterministic malicious instruction detection.
- Unicode normalization and format character removal.
- Investigation and tool selection output validation.
- Context-aware freshness and action claim validation.
- Safe advisory fallback on security rejection.
- Explicit CITYMIND_SECURITY_BLOCKED adapter error.

Verification:
- Eight new security test scenarios passed.
- Targeted regression: 141 passed.
- Full regression: 1002 passed.
- Offline fallback and adapter checks: 2 passed.

Limitations:
- Pattern-based detection is not comprehensive.
- Legitimate quoted or negated claims may be rejected.
- Live adversarial evaluation has not been repeated.
- End-to-end Promptfoo rejection reporting is unverified.
- Blocked responses must not automatically count as passes.
- Historical Promptfoo pass rate remains 66.67%.
- Passing tests do not establish complete security.

Status: implemented and offline verified.

## Tool and Action Security Review

Status: reviewed and verified within local simulation scope.

Existing controls:
- Tool allowlist and read-only authorization.
- Strict argument binding and deterministic result validation.
- Human approval, expiration and replay protection.
- Atomic execution and audit persistence.
- Proposal and audit modification guards.
- External actions and live alerts remain disabled.

Verification: 19 existing critical security tests passed in 12.12 seconds.

Remaining limitations:
- Operator identity is not authenticated.
- SQLite guards do not protect against privileged database access.
- Duplicate protection is scoped to incident ID and action type.
- Rejected execution attempts are not universally audited.
- Direct MCP client timeout and strict response limits require review.
- Security verification does not establish production readiness.

No new tests, runtime code changes or live LLM evaluations were required.

## Phase 10 Final Security Assessment

Assessment date: 2026-12-02

### Final verification

- Offline security regression: 210 passed.
- Failures: 0.
- Errors: 0.
- Skipped: 0.
- Deselected: 1168.
- Execution time: 2.83 seconds.
- Bandit final findings: 0.
- Bandit scan errors: 0.
- Dependency consistency: passed.
- Dependencies audited: 162.
- Unique open dependency vulnerabilities: 4.
- Vector store regression: 16 passed.

### Runtime security improvements

- Centralized workflow runtime budgets.
- Bounded autonomous investigation.
- API rate limiting and bounded retries.
- HTTPS destination validation.
- Centralized security audit logging.
- Correlation IDs and sensitive data redaction.
- Human approval and action audit integration.
- Explicit numeric vector embeddings.

### Evidence

- reports/security/bandit_final.json
- reports/security/pip_audit_initial.json
- reports/security/dependency_risk_register.md
- reports/security/final_regression.json
- reports/security/final_regression.xml

### Release restrictions

Offline regression passed.

Historical live Promptfoo pass rate remains 66.67%.
Live adversarial evaluation was not repeated.

Four unique ChromaDB vulnerabilities remain open.
Public production release is not approved.

Gemini evaluation remains suspended.
No live LLM calls were required for final regression.

Phase 10 technical implementation and offline
verification are complete within the documented scope.
