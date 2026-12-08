# CITYMIND Enterprise Improvement Handover

Date: 2026-12-07
Status: Paused at Stage 204.13.3 completion

## 1. Project Baseline

- Core development: 12/12 completed
- Multi-City Offline Extension: 13/13 completed
- Enterprise Improvement and Release: 0/20 completed
- Audit Findings Verification: 3/10 completed
- Branch: enterprise-improvement
- Protected branch: main
- Protected tag: v0.9.0-pre-enterprise
- Original baseline commit:
  fdd700c45c21fcdf98c7edef4a4669ae1d791c24

## 2. Development Environment

- Workspace: /workspaces/CityMind
- Python: 3.12.3
- Active environment: .venv-multiprovider
- Preserve the original .venv
- Dependency check: PASS
- Last reported free disk space: 7.4 GB
- Codex CLI: 0.174.0
- Claude Code: 2.1.337

## 3. Verified Regression Baseline

- 4120 passed
- 0 failed
- Duration: 30.08 seconds
- Network namespace isolation enabled
- Dependency compatibility: PASS
- Source modifications: none during static verification

Regression command:

    unshare --user --map-root-user --net \
      env PYTHONPATH=src \
      HF_HUB_OFFLINE=1 \
      TRANSFORMERS_OFFLINE=1 \
      HF_DATASETS_OFFLINE=1 \
      ANONYMIZED_TELEMETRY=False \
      HF_HUB_DISABLE_TELEMETRY=1 \
      .venv-multiprovider/bin/python -m pytest \
      tests/unit tests/test_dashboard_auth.py \
      -q --tb=short -W error

## 4. Stage 204.13 Progress

- [x] 204.13.1 Git Baseline and Development Environment
- [x] 204.13.2 Agent Evidence Loop and Replanning
- [x] 204.13.3 LLM and MCP Tool Integration
- [ ] 204.13.4 RAG and Semantic Memory
- [ ] 204.13.5 API Security and Persistence
- [ ] 204.13.6 Runtime Budget and Failure Recovery
- [ ] 204.13.7 Docker CI/CD and Supply Chain
- [ ] 204.13.8 AI Evaluation and Test Engineering
- [ ] 204.13.9 Data Governance and Observability
- [ ] 204.13.10 Consolidated Audit Closure

Completed subtasks refer to static inspection.
Runtime verification and remediation remain pending.

## 5. Audit Verification Results

12 of 39 audit finding identifiers reviewed.

### VERIFIED_STATIC

- CM-01: Missing integrated application entry point
- CM-02: Unresolvable independent measurement gap
- CM-14: LLM provider control disparities
- CM-15: Advisory budget exhaustion
- CM-21: MCP typed exception handling gaps
- CM-22: Investigation history divergence
- CM-25: MCP working-directory dependency
- CDX-04: Persistence divergence, traced scope
- CDX-08: Tool advertisement and dispatch mismatch

### PARTIALLY_VERIFIED_STATIC

- CM-04: Model-directed tool results do not influence
  subsequent evidence evaluation or decisions.
  Fixed MCP graph is a counterexample.
- CDX-02: Tool and replanned evidence omitted
  from the advisory prompt.

### NOT_REPRODUCIBLE_STATIC

- CDX-06: The theoretical 12-step graph route is
  currently unreachable. Reassess after integration.

These findings are not remediated.
Finding identifiers may overlap.

## 6. Engineering Decisions

- Preserve fail-closed behavior.
- Never fabricate physical corroboration.
- Separate unresolved investigation history from
  incident promotion and operational actions.
- Reuse existing investigation record infrastructure.
- Preserve deterministic decision authority.
- Keep human approval requirements.
- Prefer an integrated offline replay execution path.
- Align tool advertisement, selection and dispatch.
- Preserve explicit synthetic evidence provenance.
- Do not treat synthetic fixtures as real observations.
- Do not increase budgets to conceal routing defects.
- Recalculate graph steps after adding reachable paths.
- Preserve completed deterministic results when
  optional advisory execution fails.
- Keep live providers and operational deployment disabled.
- Avoid unnecessary frameworks and dependencies.

## 7. Verification Reports

Reports stored outside the Git repository:

- /workspaces/CityMind_Claude_Enterprise_Audit.txt
- /workspaces/CityMind_Codex_Enterprise_Audit.md
- /workspaces/CityMind_204_13_2_Verification.md
- /workspaces/CityMind_204_13_3_Verification.md

Raw audit reports should not be published without
a separate disclosure and secret-safety review.

## 8. Backup Status

Baseline backup directory:

    /workspaces/citymind-backups/

Baseline archive and SHA256 file were created,
verified in Codespaces and downloaded by the owner.

Local downloaded checksum verification remains open.

The archive contains reports and environment metadata,
not a complete workspace or database backup.

## 9. Working Method

- ChatGPT: architecture and task coordination
- Codex: scoped inspection and implementation
- Claude Code: independent critical review
- Owner: execution, approval, commit and push

During verification:
- Read-only repository access
- No source changes
- No live application LLM calls
- No live data-provider calls
- No new dependencies
- No Azure or AWS operations
- No paid API usage

After each Codex task, export the latest assistant
message from its local JSONL session into a
stage-specific Markdown file outside the repository.

Naming:

    /workspaces/CityMind_204_13_X_Verification.md

Provide the Markdown export command with every
new Codex task. Upload the resulting report to ChatGPT.

## 10. Resume Instructions

Next task:

204.13.4 — RAG and Semantic Memory Verification

Inspect:

- Retrieval and metadata filtering
- Semantic memory integrity
- Numeric vector memory usage
- Knowledge and incident provenance
- Evidence attribution
- Retrieval evaluation
- Prompt injection boundaries

Primary related findings:
CM-11, CM-12, CM-13 and CDX-07.

Use read-only Codex mode.
Do not implement changes yet.
Continue the remaining audit verification stages
before starting Stage 204.14.

The latest checkpoint is a documentation checkpoint,
not an enterprise production release.

---

## 204.13 Final Audit Closure

Checkpoint date: 2026-12-07

This section supersedes earlier audit progress counts
and verification statuses in this handover.

### Final Status

- Stage 204.13: COMPLETED (static verification).
- Verification subtasks: 10/10.
- Original audit IDs reviewed: 39/39.
- VERIFIED_STATIC: 33.
- PARTIALLY_VERIFIED_STATIC: 5.
- NOT_REPRODUCIBLE_STATIC: 1.
- Deduplicated engineering issues: 22.
- Remediated engineering issues: 0/22.
- Production approval: NOT GRANTED.
- Live provider activation: NOT AUTHORIZED.

### Engineering Priority Distribution

- P0: 3.
- P1: 10.
- P2: 6.
- P3: 3.

### Consolidated Engineering Backlog

| ID | Engineering issue | Priority | Stage |
|---|---|---|---|
| ENG-001 | Evidence Loop Correctness | P0 | 204.14 |
| ENG-002 | API Authorization | P0 | 204.15 |
| ENG-003 | Docker and Release Integrity | P0 | 204.16 |
| ENG-004 | Integrated Agent Execution | P1 | 204.17 |
| ENG-005 | MCP Tool Contracts | P1 | 204.18 |
| ENG-006 | Semantic Retrieval | P1 | 204.19 |
| ENG-007 | Numeric Memory | P2 | 204.19 |
| ENG-008 | LLM Grounding | P1 | 204.20 |
| ENG-009 | AI Evaluation | P1 | 204.21-22 |
| ENG-010 | Runtime and Failure Recovery | P1 | 204.23 |
| ENG-011 | Persistence and Provenance | P1 | 204.24 |
| ENG-012 | Observability and Correlation | P2 | 204.25 |
| ENG-013 | Network and Provider Security | P1 | 204.26 |
| ENG-014 | Supply Chain | P2 | 204.26 |
| ENG-015 | Readiness | P2 | 204.27 |
| ENG-016 | Admission and Rate Limiting | P2 | 204.27 |
| ENG-017 | Portability | P2 | 204.18 |
| ENG-018 | Data Governance | P1 | 204.29 |
| ENG-019 | Production Authority | P1 | 204.29 |
| ENG-020 | Architecture Simplification | P3 | 204.28 |
| ENG-021 | Professional Documentation | P3 | 204.11 |
| ENG-022 | Temporal Reproducibility | P3 | 204.22 |

### Final Verification Reconciliation

- CM-17 concerns quota, activation clock and origin trust.
- CM-18 concerns production action authority.
- CM-20 concerns incident idempotency and migrations.
- CDX-05 requires deployment-specific trust verification.
- CDX-06 is not reproducible in the current reachable
  default graph topology. Reassess after new routes.
- CDX-11 remains partially verified because internal
  correlation exists without an end-to-end durable join.
- CM-28 confirms a fixed fixture date, not an observed
  stale-data failure.
- Active-environment SDK inspection in 204.13.6
  supersedes legacy-environment inspection in 204.13.3.

### Protected Baseline

- Branch: enterprise-improvement.
- Protected tag: v0.9.0-pre-enterprise.
- Protected source commit:
  fdd700c45c21fcdf98c7edef4a4669ae1d791c24.
- Previous documentation checkpoint:
  f2ce6a11ff468f69a561dcc07a574dd5c948d1a0.
- Source changes during Stage 204.13: none.
- Python environment: .venv-multiprovider.
- Historical offline regression: 4120 passed, 0 failed.
- Historical regression duration: 30.08 seconds.
- Dependency compatibility: PASS.
- Disk available at closure: 6.8 GB.
- No new regression was executed during static closure.

### Audit Evidence and Backup

Detailed reports are retained outside the repository:

- /workspaces/CityMind_Claude_Enterprise_Audit.txt
- /workspaces/CityMind_Codex_Enterprise_Audit.md
- /workspaces/CityMind_204_13_2_Verification.md
- /workspaces/CityMind_204_13_3_Verification.md
- /workspaces/CityMind_204_13_4_Verification.md
- /workspaces/CityMind_204_13_5_Verification.md
- /workspaces/CityMind_204_13_6_Verification.md
- /workspaces/CityMind_204_13_7_Verification.md
- /workspaces/CityMind_204_13_8_Verification.md
- /workspaces/CityMind_204_13_9_Verification.md
- /workspaces/CityMind_204_13_10_Verification.md

Authoritative consolidated remediation plan:
 /workspaces/CityMind_204_13_10_Verification.md

Checksum manifest:
 /workspaces/CityMind_204_13_SHA256SUMS.txt

All eleven audit report checksums passed.

Backup location:
 /workspaces/citymind-backups/checkpoint-204.13/

The backup contains audit evidence, not a complete
application, database, model or environment backup.
Local downloaded archive verification remains an
owner responsibility.

### Next Stage: 204.14

Evidence Loop and Replanning Engineering.

Primary engineering issue: ENG-001.
Supporting narrow history persistence slice: ENG-011.

Planned implementation subtasks:

1. 204.14.1 - Evidence Loop Characterization and
   Behavioral Tests.
2. 204.14.2 - Deterministic Evidence State Machine.
3. 204.14.3 - Independent Evidence and Synthetic Replay.
4. 204.14.4 - Safe-Stop History Persistence and Closure.

Implementation requires explicit owner approval.

### Mandatory Implementation Boundaries

- Preserve deterministic decision authority.
- Preserve independent physical evidence requirements.
- Never treat synthetic evidence as verified physical data.
- Do not promote unresolved investigations to incidents.
- Keep synthetic replay isolated from production writers.
- Do not enable live providers.
- Keep Vienna and Barcelona live access blocked.
- Preserve sticky runtime limits and human approval.
- Do not increase default budgets without measured need.
- Do not install dependencies without explicit approval.
- Do not use paid APIs or create cloud resources.
- Do not automatically commit or push.
- Run relevant behavioral tests and offline regression.
- Obtain independent read-only review for critical changes.

### Working Method

- ChatGPT: architecture, specifications and acceptance.
- Codex: scoped implementation and authorized tests.
- Claude Code: independent read-only technical review.
- Owner: final approval, commits and pushes.

Continue the established Codex JSONL-to-Markdown
export method with stage-specific files outside
the repository and restrictive file permissions.

### Remaining Limitations

Static audit completion does not mean remediation
completion or production readiness.

Authorized independent physical evidence and trusted
primary sensor identity remain unavailable.

Current legal rights, live model quality, actual
container startup, runtime recovery, deployed security,
and production telemetry require separate verification.

No new enterprise maturity score has been assigned.

---

## 204.14.1 Characterization Closure

Date: 2026-12-07

### Implementation

- Stage 204.14.1: characterization tests implemented.
- Task 204.14.1A: independent review hardening implemented.
- Primary issue: ENG-001 (P0), remains open.
- Production source modifications: none.
- New dependencies: none.

New test module:

tests/unit/test_evidence_loop_characterization.py

- Final size: 611 lines.
- Initial characterization cases: 23.
- Additional temporal boundary cases: 12.
- Total new cases: 35.

### Executed Regression Evidence

- Original protected baseline: 4120 passed.
- Initial targeted execution: 30 passed.
- Initial owner regression: 4143 passed.
- Hardened targeted execution: 42 passed in 3.70s.
- Final owner offline regression:
  4155 passed in 22.88s.
- Failed tests: 0.
- Dependency compatibility: PASS.

Final regression used a disposable working copy,
temporary HOME, disabled external telemetry,
and an isolated network namespace.

Codex sandbox blocked local socket-pair writes.
The owner completed full regression in the normal
Codespaces terminal under network isolation.

### Independent Claude Code Review

Verdict: APPROVED_WITH_NON_BLOCKING_FINDINGS.

The review covered the initial 521-line implementation.

- P0: 0.
- P1: 0.
- P2: 2.
- P3: 5.

Subsequent Task 204.14.1A addressed:

- P2-1: temporal admission boundary coverage.
- P2-2: normal and historical persistence assertions.
- P3-1: temporary API history characterization.
- P3-2: provider sentinel documentation.
- P3-3: side-effect spy documentation.

The final 611-line revision passed owner regression.
It was not independently re-reviewed by Claude.

Deferred:

- P3-4: invalid initial evidence graph routing,
  assigned to 204.14.2.
- P3-5: API deadline response coverage,
  assigned to 204.15.

### Preserved Safety Contracts

- Independent physical evidence remains mandatory
  for fresh elevated investigation sufficiency.
- Modeled weather cannot establish corroboration.
- Same-source historical readings cannot establish
  independent physical corroboration.
- Unresolved investigations remain fail-closed.
- No incident, vector, proposal or action writes
  are permitted for unresolved investigations.
- Hard runtime limits remain sticky.
- Default runtime budgets remain unchanged.

### Observed Runtime Accounting

- Normal and stale elevated graph: 7 steps.
- Elevated safe stop: 7 steps and 2 tool calls.
- Six-step cap: hard termination.
- One-tool cap: hard termination.
- Exact deadline: RuntimeDeadlineExceeded.

### External Implementation Evidence

- /workspaces/CityMind_204_14_1_Implementation.md
- /workspaces/CityMind_204_14_1_Claude_Review.md
- /workspaces/CityMind_204_14_1A_Implementation.md

### Next Task

204.14.2 - Deterministic Evidence State Machine.

This is the first production source implementation.

Preserve the accepted characterization baseline.
Introduce explicit evidence admission, per-gap
assessment, typed attempt outcomes, bounded
replanning and terminal outcome semantics.

Do not activate live providers or introduce
synthetic physical-evidence authority.

Independent physical evidence simulation belongs
to 204.14.3. Safe-stop history persistence belongs
to 204.14.4.

---

## 204.14.2 State Machine Closure

Date: 2026-12-07

### Implementation

- Stage 204.14.2: deterministic evidence state machine.
- Task 204.14.2A: independent review test hardening.
- Primary engineering issue: ENG-001 (P0), remains open.
- First enterprise production source implementation.
- Six production files modified.
- One characterization test file modified.
- No new dependencies.
- No runtime budget increases.
- No live provider activation.
- Public API and CLI history schemas preserved.

### Implemented Architecture

- Evidence admission separated from evidence sufficiency.
- Explicit deterministic per-gap assessment.
- Typed collection attempt outcomes.
- Bounded reason codes.
- Allowlisted source selection.
- Attempted-source tracking and bounded replanning.
- Evidence identity deduplication.
- Provider and evidence-kind validation.
- Evidence record-capacity enforcement.
- Strengthened terminal routing guard.
- Compatibility projections derived from internal state.

New internal state fields:

- investigation_attempts
- investigation_gap_assessments

Collection outcomes:

- accepted
- empty
- rejected
- conflicting
- unavailable

### Modified Production Files

- src/citymind/investigation/state.py
- src/citymind/investigation/planner.py
- src/citymind/investigation/collector.py
- src/citymind/investigation/evaluator.py
- src/citymind/investigation/controller.py
- src/citymind/investigation/reporting.py

Test module:

tests/unit/test_evidence_loop_characterization.py

Combined implementation and hardening diff:

- 574 insertions.
- 139 deletions.
- Seven modified files, excluding this handover update.

### Executed Regression Evidence

- Protected original baseline: 4120 passed.
- Previous accepted checkpoint: 4155 passed.
- Initial targeted regression: 483 passed in 3.96s.
- Initial owner full regression: 4163 passed in 23.12s.
- Hardened targeted regression: 491 passed in 4.12s.
- Final owner full regression: 4171 passed in 23.60s.
- Failed tests: 0.
- Dependency compatibility: PASS.
- Tested source identity: PASS.
- Production hash integrity: six of six PASS.
- Total characterization cases: 51.
- Net new cases in 204.14.2 and 204.14.2A: 16.

The owner executed full regression using a disposable
working copy, clean temporary HOME, isolated network
namespace, disabled dotenv loading and telemetry,
offline model flags, and warnings treated as errors.

Codex sandbox local socket-pair writes remain blocked
by EPERM. Owner execution completed full regression.

### Independent Claude Production Review

Verdict: APPROVED_WITH_NON_BLOCKING_FINDINGS.

- P0: 0.
- P1: 0.
- P2: 1.
- P3: 3.

The reviewer confirmed separation of admission and
sufficiency, bounded replanning, runtime accounting,
and fail-closed behavior on the traced production paths.

The review was static. Execution evidence was supplied
by Codex and the owner.

### Review Hardening

Task 204.14.2A modified only the characterization tests.

- P2-1: independent duplicate-ID, wrong-provider and
  wrong-kind admission cases.
- P3-1: documented attempt-summary limitations.
- P3-3: file-open failure, oversized candidate batch
  and contradictory terminal routing tests.

All six production file SHA-256 hashes remained unchanged
during test hardening and matched owner verification.

The final test additions were not independently
re-reviewed by Claude. Production code was unchanged
after the independent production review.

### Remaining Review Findings

- P3-1: partial conflicts and read failures may be
  summarized rather than separately reported.
- P3-2: terminal router assumes required assessment-set
  completeness. No reachable violating path was found.
  Reassess during 204.14.3.
- P3-3: operational sufficiency remains unreachable
  for real fresh elevated investigations.

Previous P3-4 invalid-initial-evidence graph routing
coverage was implemented in 204.14.2.

API deadline-response testing remains assigned to 204.15.

### Preserved Safety Contracts

- Real independent physical evidence remains unavailable.
- Weather resolves meteorological context only.
- Same-stream history resolves temporal context only.
- Declared origin does not establish physical authority.
- Unresolved investigations remain fail-closed.
- No unresolved incident, vector, proposal or action
  writes were observed in tested routes.
- Hard runtime failures preserve their first cause.
- Existing temporal admission contracts are unchanged.
- No live sources or operational authority were added.

### Runtime Accounting

Default limits remain:

- Two collection rounds.
- Four evidence records.
- Ten agent steps.
- Three-round configurable ceiling.

Executed routes:

- Normal and historical: 7 steps, 0 tools.
- Invalid initial evidence: 5 steps, 0 tools.
- Malformed measurement: 1 step, 0 tools.
- Elevated safe stop: 7 steps, 2 tools.
- Exact seven-step and two-tool caps: safe stop.
- Six-step cap: hard termination.
- One-tool cap: hard termination.
- Exact deadline: RuntimeDeadlineExceeded.

### External Implementation Evidence

- /workspaces/CityMind_204_14_2_Implementation.md
- /workspaces/CityMind_204_14_2_Claude_Review.md
- /workspaces/CityMind_204_14_2A_Implementation.md

### Next Task

204.14.3 - Independent Evidence and Synthetic Replay.

Required design constraints:

- Separate simulation and operational evidence semantics.
- Synthetic agreement must not resolve the real
  independent_measurement gap.
- Synthetic replay must not produce operational
  sufficient status or production writer authority.
- Validate source, station, sensor and observation identity.
- Validate lineage, pollutant, unit, location and timing.
- Detect duplicate and conflicting observations.
- Use an explicit fixture-only comparison policy.
- Assess cross-attempt conflicts where applicable.
- Preserve visible disagreement.
- Reassess terminal assessment-set completeness.
- Preserve bounded execution and hard runtime limits.
- No incident, vector, proposal or action writes from replay.
- No live provider activation.
- No new dependencies or public authority parameters.

API safe-stop history persistence remains assigned
to 204.14.4.

ENG-001 is partially addressed but remains open.
No new enterprise maturity score has been assigned.

---

## 204.14.3 Independent Evidence Closure

Date: 2026-12-07

### Implementation

- Stage 204.14.3: Independent Evidence and Synthetic Replay.
- Task 204.14.3A: Independent Review Hardening.
- Primary engineering issue: ENG-001 (P0), remains open.
- Four production modules added or modified.
- Two test modules added or modified.
- No new dependencies.
- No public schema changes.
- No operational provider activation.
- No production runtime budget increases.

### Implemented Architecture

- Deterministic independent-fixture comparison.
- Immutable synthetic fixture identity registry.
- Stable source, station, sensor and stream identities.
- Observation identity derived from lineage and UTC time.
- Explicit measurement comparability rules.
- Duplicate and conflict detection.
- Deterministic conflict and disagreement precedence.
- Exact arithmetic for fixture agreement.
- Separate in-memory synthetic replay.
- Distinct simulation-only result model.
- Shared pure validators and RuntimeBudget.
- Operational terminal assessment completeness guard.

The synthetic replay does not execute the operational
agent graph, collector or production writer chain.

### Implementation Files

New:

- src/citymind/investigation/fixture_comparison.py
- src/citymind/investigation/synthetic_replay.py
- tests/unit/test_synthetic_replay.py

Modified:

- src/citymind/investigation/evaluator.py
- src/citymind/investigation/reporting.py
- tests/unit/test_evidence_loop_characterization.py

### Fixture-Only Comparison Policy

- Fixed UTC reference: 2025-01-15T12:00:00Z.
- Pollutant: pm25.
- Unit: micrograms per cubic meter.
- Numeric range: 0 to 10000 inclusive.
- Exact registered fixture site.
- Primary freshness: 0 to 24 hours inclusive.
- Candidate time difference: at most five minutes.
- Agreement tolerance: at most five micrograms per cubic meter.
- Weather context: absolute one-hour window.
- History context: strictly positive age, at most 24 hours.
- Observation time <= retrieval time <= reference time.

These values are synthetic test policies only.
They are not approved operational, regulatory,
medical, calibration or environmental standards.

Production PM2.5 thresholds remain unchanged.

### Executed Synthetic Replay Evidence

Positive example:

- Primary fixture: 42.
- Independent fixtures: 44 and 43.
- Weather context valid.
- Historical context valid.
- Result: simulation_agreement.
- Reason: within_fixture_tolerance.
- Three charged in-memory steps.
- Zero tool calls.
- Zero LLM calls.

Negative scenarios:

- Independent disagreement.
- Conflicting candidates.
- Duplicate observation.
- Shared sensor or underlying lineage.
- Unknown or forged fixture identity.
- Invalid pollutant, unit, location or timestamp.
- Invalid numeric values.
- Incomplete context.
- Evidence capacity exhaustion.
- Hard runtime exhaustion.

An agreeing candidate cannot hide a relevant
conflicting or disagreeing comparable candidate.

The replay accepts one complete bounded batch.
It retains no state across invocations.

### Operational Authority Boundary

- Synthetic agreement is not operational sufficiency.
- The real independent_measurement gap remains unavailable.
- Synthetic fixtures are not registered operational sources.
- Operational registry remains weather and PM2.5 history.
- No public synthetic authority or activation parameter.
- Synthetic results cannot pass operational routing
  as sufficient investigation results.
- Real fresh elevated investigations remain fail-closed.

Positive, negative and exhausted replay tests
observed zero production writer calls.

No real physical corroboration has been established.

### Terminal Completeness

Previous 204.14.2 P3-2 finding:

- Operational graph router: remediated.
- Standalone cache service: defense in depth deferred.

The router derives required gaps from validated
primary evidence and checks assessment completeness.

Claimed resolutions are recalculated from admitted
evidence through the operational evaluator.

False sufficient and false not_required elevated
states were tested and routed to safe_stop.

Normal and historical operational decisions and
temporary SQLite persistence remain preserved.

No reachable standalone service defect was established.

### Runtime Accounting

Existing operational defaults remain:

- Two collection rounds.
- Four evidence records.
- Ten agent steps.
- Three-round configurable ceiling.

Synthetic replay:

- Positive execution: three in-memory steps.
- Zero tool and LLM calls.
- Exact three-step cap succeeds.
- Two-step cap hard-stops.
- Four submitted context and candidate records permitted.
- Five records refused before candidate inspection.
- Deadline expiry suppresses successful agreement.
- Sticky first-cause termination preserved.

Replay steps are not operational graph steps.

### Initial Independent Production Review

Verdict: APPROVED_WITH_NON_BLOCKING_FINDINGS.

- P0: 0.
- P1: 0.
- P2: 2.
- P3: 3.

The reviewer found no synthetic-to-operational
authority promotion or production writer path.

All six reviewed file hashes matched the owner
regression revision.

### 204.14.3A Review Hardening

P2-1: Explicit finite weather validation.

Pre-fix reproduction using Pydantic 2.14.4 showed
NaN already rejected in temperature, humidity and wind.

The suspected NaN acceptance defect was not reproduced.

Explicit shared validate_number validation was added
as defense-in-depth hardening.

Existing inclusive bounds were preserved:

- Temperature: -100 to 70.
- Humidity: 0 to 100.
- Wind: 0 to 500.

P2-2: Masked forged-independent router test.

The new test uses a real elevated investigation with
valid admitted weather and historical evidence.

Only the independent assessment and necessary
terminal claims are forged.

The real router returns safe_stop.

P3-1: Same-sensor diagnostic characterized.
P3-2: Invalid-container diagnostic characterized.
P3-3: Additional isolated tests implemented.

Additional tests cover:

- Same sensor with distinct candidate lineages.
- Positive weather time-window boundary.
- Exact arithmetic precision sensitivity.
- Non-finite weather values.
- Inclusive weather field bounds.

Only synthetic_replay.py and the two test modules
changed during review hardening.

The evaluator, reporting and fixture comparison
modules remained byte-identical to the reviewed revision.

### Final Focused Independent Review

Verdict: APPROVED.

New findings:

- P0: 0.
- P1: 0.
- P2: 0.
- P3: 0.

Previous finding disposition:

- P2-1: closed.
- P2-2: closed.
- P3-1: characterized, limitation retained.
- P3-2: characterized, limitation retained.
- P3-3: closed.

Required additional fixes: none.

All six final SHA-256 hashes matched.
The final owner regression copy was independently
confirmed byte-identical to the workspace.

The review was static, with supplied execution evidence.
No independent test or mutation execution was claimed.

### Executed Regression Evidence

- Protected original baseline: 4120 passed.
- Previous accepted checkpoint: 4171 passed.
- Initial targeted regression: 575 passed in 8.50s.
- Initial owner full regression: 4255 passed in 23.58s.
- Hardened targeted regression: 591 passed in 6.83s.
- Final owner full regression: 4271 passed in 22.97s.
- Net new tests in 204.14.3 and 204.14.3A: 100.
- Net new tests since protected baseline: 151.
- Failed tests: 0.
- Dependency compatibility: PASS.
- Final six-file SHA-256 verification: PASS.
- Tested source identity: PASS.

The owner executed the full suite with a disposable
working copy, clean temporary HOME, isolated network
namespace, disabled dotenv and telemetry, offline
model flags, and warnings treated as errors.

Codex sandbox socket-pair send remains blocked by EPERM.
The owner completed the full offline regression.

### Remaining Limitations

- No authorized independent physical measurement source.
- No trusted operational primary sensor identity.
- No approved operational comparison policy.
- Same-sensor contradictions across streams can be
  classified as rejection rather than conflict.
- Invalid container type and capacity overflow share
  one bounded diagnostic reason.
- Operational partial conflicts and read failures
  remain summarized in collection attempt outcomes.
- Standalone cache-service defense in depth deferred.
- API safe-stop history persistence not yet implemented.

ENG-001 remains open.

### External Implementation Evidence

- /workspaces/CityMind_204_14_3_Implementation.md
- /workspaces/CityMind_204_14_3_Claude_Review.md
- /workspaces/CityMind_204_14_3A_Implementation.md
- /workspaces/CityMind_204_14_3A_Claude_Review.md

### Next Task

204.14.4 - Safe-Stop History Persistence.

Required design constraints:

- Save history only after a completed operational safe stop.
- Hard runtime termination must not create a history record.
- No confirmed incident for unresolved evidence.
- Nullable incident association.
- Set API record origin internally to user_supplied.
- Never pass synthetic replay results to the history writer.
- Return history receipt only after successful persistence.
- On expected persistence failure, preserve the safe-stop
  decision and report history unavailable.
- Handle coordinator-rejected results separately.
- Preserve normal and historical operational persistence.
- No vector, proposal or action writes from unresolved cases.
- No database migrations or general idempotency redesign.
- Preserve existing runtime budgets and safety boundaries.

Independent reviewer identified no prerequisite
blocking 204.14.4.

No new enterprise maturity score has been assigned.

---

## 204.14.4 Safe-Stop History Persistence Closure

Date: 2026-12-07

### Implementation Scope

- Task 204.14.4: Safe-Stop History Persistence.
- Task 204.14.4A: Persistence Review Hardening.
- Primary issue: ENG-001, partially remediated and open.
- Related persistence issue: ENG-011, deferred to 204.24.
- Five modified tracked implementation and test files.
- Cumulative implementation diff: 557 insertions, 68 deletions.
- No new dependencies.
- No database migrations.
- No operational provider activation.
- No request schema changes.
- No authorization policy changes.
- Existing graph and runtime limits preserved.

### Modified Files

- src/citymind/api/routers/investigations.py
- src/citymind/investigation/records.py
- src/citymind/investigation/service.py
- tests/unit/test_evidence_loop_characterization.py
- tests/unit/test_synthetic_replay.py

### Previous Root Cause

The operational graph ended unresolved investigations
at the investigation_safe_stop node, before incident memory.

The API returned the result without saving investigation
history.

The standalone cache CLI independently used the existing
InvestigationRecord model and history repository.

### Implemented Persistence Architecture

Eligible completed operational API safe stops now create
one investigation-history record using the existing
InvestigationRecord and SQLite repository.

The history eligibility boundary requires:

- Assigned operational investigation.
- Decision insufficient_evidence.
- Investigation status insufficient.
- Supported terminal stop reason.
- Validated primary measurement.
- Complete recomputed gap assessments.
- Consistent remaining-gap projection.
- Independent measurement unavailable.
- Consistent safe-stop report.
- No incident_id or memory_status key.

Caller-provided decision, origin, authority or receipt
claims cannot establish persistence eligibility.

The existing request schema rejects extra fields.

### Supported Stop Reasons

- round_limit_reached.
- evidence_limit_reached.
- no_additional_source.

The default elevated API path reaches round_limit_reached.

The other two reasons were exercised through real operational
graph runs with test-only investigation limits, followed by
the actual internal history persistence boundary.

No production default limit was increased.

### Record and Provenance Contract

- Existing schema version 1.
- Investigation UUID.
- UTC recorded_at.
- Server-controlled measurement_origin=user_supplied.
- Validated measurement value and observation time.
- Investigation status and decision.
- Severity and data status.
- Collection rounds.
- Stop reason.
- Attempted source names.
- Remaining unresolved gaps.
- Admitted evidence snapshots.
- incident_id=null.
- LLM and live-alert flags false.

The existing schema does not store the complete required-gap
set, per-gap assessments, per-attempt reasons or full report.

The record is an investigation-history entry, not a confirmed
incident or verified physical sensor observation.

### Public API Receipt Contract

history_status=saved:

- The existing repository save completed successfully.
- Returned UUID matches the investigation record UUID.
- history_id contains that UUID as a string.

history_status=unavailable:

- An expected persistence failure occurred.
- The completed operational safe-stop result is preserved.
- No history_id is returned.
- No automatic retry occurs.

history_status=not_applicable:

- The returned graph result is outside the eligible scope.
- No history save is attempted.
- No history_id is returned.

Existing memory_status and incident_id semantics are preserved.

Hard graph runtime failures retain HTTP 503.
Unexpected failures retain generic HTTP 500.

### Executed SQLite Persistence Evidence

A real eligible operational API investigation used:

- PM2.5 value: 42 micrograms per cubic meter.
- Measured at: 2025-01-15T11:45:00Z.
- Weather context resolved.
- Temporal context resolved.
- Independent measurement unavailable.
- Decision: insufficient_evidence.
- Stop reason: round_limit_reached.

The API attempted one history save.

The returned history UUID matched an actual stored SQLite row
and existing history list and detail handler results.

The row retained user_supplied origin, null incident link,
two collection rounds and four evidence snapshots.

A separate cache CLI run created a distinct record with
trusted_local_cache origin.

The CLI snapshot projection was moved into records.py for
shared use without changing its valid-evidence behavior.

### Ineligible and Ordinary Results

- Coordinator rejection: no history save.
- Invalid initial evidence: no history save.
- Hard graph runtime termination: no history save.
- Synthetic replay: no production history save.
- Normal API investigation: existing incident path preserved.
- Historical API investigation: existing incident path preserved.

Invalid initial evidence is excluded because the current
durable model requires a validated primary measurement.

### Transaction and Receipt Ambiguity

A regression test committed a real SQLite history row and
then simulated acknowledgement loss.

The API returned unavailable, omitted history_id and made
no retry. The committed row remained readable.

Unavailable does not prove absence of a stored record.

No exactly-once, deduplication or general idempotency
guarantee is claimed.

### Runtime Accounting

Successful default elevated safe stop:

- Seven graph steps.
- Two collection tool calls.
- Zero LLM calls.

The graph runtime context is cleared before history save.

History save is synchronous and runs outside the existing
graph deadline while the API execution slot remains held.

The slot is released in finally.

No end-to-end persistence deadline is established.

Existing hard runtime exceptions and sticky first-cause
termination remain unchanged.

### Initial Independent Production Review

Verdict: APPROVED_WITH_NON_BLOCKING_FINDINGS.

Findings:

- P0: 0.
- P1: 0.
- P2: 1.
- P3: 3.

The reviewer found no reachable operational authority
bypass, false receipt, synthetic production-history path
or unresolved incident writer path.

### 204.14.4A Review Hardening

P2-1: Corrupt history database failure handling.

Executed pre-fix reproduction:

- Real completed operational safe stop.
- One history save attempt against a temporary non-SQLite file.
- Exact sqlite3.DatabaseError.
- SQLite error code SQLITE_NOTADB.
- Generic HTTP 500.
- Completed safe-stop response lost.
- No receipt.

The defect was reproduced and corrected.

Final expected storage failure classification:

- OSError and subclasses.
- sqlite3.OperationalError and subclasses.
- Exact sqlite3.DatabaseError.

ProgrammingError, IntegrityError and unsupported database
exception subclasses retain generic unexpected-error handling.

Record construction and receipt verification remain outside
the expected storage-error catch.

The real-file regression verifies preservation of the
original report, unavailable status, no history receipt,
one save attempt and unchanged invalid database bytes.

No database repair, deletion or automatic retry was added.

P3-1: Startup MCP import isolation.

Eligibility evaluator and reporting imports are now lazy.

Fresh-process tests verified import-time isolation at:

- Investigation router.
- Assembled API router.
- citymind.main.

None loads the MCP package or the two tested CityMind MCP
modules through the corrected startup import path.

MCP remains a declared dependency.
Investigation execution can still load MCP modules.
This is import-time isolation, not removal of MCP dependency.

P3-2: Independent eligibility regression coverage.

New isolated tests cover:

- Unexpected incident_id.
- Unexpected memory_status.
- Incorrect remaining gaps with consistent report projection.

Previous missing-assessment and missing-report tests remain.

Actual configured graph outcomes exercise
evidence_limit_reached and no_additional_source.

Both persist real SQLite history rows with matching UUIDs,
correct terminal reasons and null incident associations.

P3-3: Bounded storage diagnostics.

Expected storage failures emit one bounded warning:

- filesystem_error.
- sqlite_operational_error.
- sqlite_database_error.

No raw exception messages, paths, credentials, database
contents or expected-error tracebacks are included.

No external telemetry was introduced.

### Final Focused Independent Review

Verdict: APPROVED.

New findings:

- P0: 0.
- P1: 0.
- P2: 0.
- P3: 0.

All four previous 204.14.4 findings are closed.

Required additional fixes: none.

All nine final SHA-256 values matched at review start and end.

All five modified files matched the owner regression copy.

The other seven reviewed files were unchanged during
204.14.4A hardening.

Review conclusions are static with supplied execution evidence.

No independent test, mutation or application execution
was claimed.

### Executed Regression Evidence

- Previous accepted checkpoint: 4271 passed.
- Initial targeted regression: 616 passed in 9.51s.
- Initial owner full regression: 4286 passed in 24.32s.
- Hardened targeted regression: 626 passed in 10.52s.
- Final owner full regression: 4296 passed in 25.54s.
- Net new tests in 204.14.4: 15.
- Net new tests in 204.14.4A: 10.
- Combined new tests: 25.
- Failed tests: 0.
- Dependency compatibility: PASS.
- Final nine-file hash integrity: PASS.
- Complete tracked source and test identity: PASS.

Owner execution used a disposable working copy, clean HOME,
isolated network namespace, disabled dotenv and telemetry,
offline model flags and warnings treated as errors.

Codex sandbox socket-pair send remains blocked by EPERM.
The owner completed the full offline regression.

The focused API persistence tests execute direct handlers.
They do not establish real ASGI authentication or
authorization coverage.

### External Implementation and Review Evidence

- /workspaces/CityMind_204_14_4_Implementation.md
- /workspaces/CityMind_204_14_4_Claude_Review.md
- /workspaces/CityMind_204_14_4A_Implementation.md
- /workspaces/CityMind_204_14_4A_Claude_Review.md

---

## 204.14 Consolidated Closure

Date: 2026-12-07

Stage: Evidence Loop and Replanning Engineering.

Technical status: completed within planned offline scope.

All four planned implementation slices and their
review-hardening revisions are accepted.

### Completed Slices

| Slice | Net new tests | Final full regression |
|---|---:|---:|
| 204.14.1 and 1A | 35 | 4155 |
| 204.14.2 and 2A | 16 | 4171 |
| 204.14.3 and 3A | 100 | 4271 |
| 204.14.4 and 4A | 25 | 4296 |
| Total | 176 | 4296 |

Original protected baseline: 4120 passed.

Final accepted regression: 4296 passed in 25.54s.

Total test-count increase: 176, approximately 4.27 percent.

Test-count growth is not an enterprise maturity score.

### Consolidated Engineering Achievements

- Evidence loop behavioral characterization.
- Deterministic bounded collection and replanning.
- Typed collection attempt outcomes.
- Explicit per-gap assessments.
- Evidence source and admission checks.
- Duplicate and conflict rejection.
- Terminal completeness at the operational graph router.
- Immutable synthetic fixture identity registry.
- Independent fixture comparison.
- Exact arithmetic for fixture comparison.
- Isolated bounded synthetic replay.
- Synthetic-to-operational authority separation.
- Durable eligible unresolved API investigation history.
- Server-controlled measurement origin.
- Nullable unresolved incident association.
- Truthful history persistence receipts.
- Expected storage failure isolation.
- Commit acknowledgement ambiguity characterization.
- Corrupt history database fail-safe response.
- API startup import-time MCP isolation.
- Bounded storage diagnostics.
- Preserved normal, historical and CLI behavior.
- Preserved hard runtime termination.

### ENG-001 Remediation Disposition

Issue: ENG-001.
Original priority: P0.
Status: PARTIALLY REMEDIATED, OPEN.

Stage 204.14 delivers bounded deterministic evidence
engineering and safe persistence within the offline scope.

The following operational prerequisites remain missing:

1. Authorized independent physical measurement source.
2. Trusted operational primary sensor identity.
3. Approved operational comparison policy.

The real independent_measurement gap remains unavailable.

Fresh elevated operational investigations therefore
continue to terminate safely with insufficient evidence.

Synthetic agreement provides no operational authority.

No production readiness or physical corroboration
certification is claimed.

### Retained Limitations and Roadmap Ownership

204.15:

- Actual HTTP authentication and authorization.
- Role matrix and endpoint access verification.
- Rejected request side-effect isolation.

204.18:

- Broader MCP orchestration and dependency architecture.

204.23:

- End-to-end runtime budgeting.
- History persistence outside graph deadline.
- General runtime failure recovery.

204.24:

- General history and incident idempotency.
- Transaction acknowledgement ambiguity.
- Exactly-once semantics, if feasible and specified.
- Database recovery and migration policy.
- Complete durable provenance.
- Standalone cache-service terminal-completeness
  hardening to be reassessed.

204.25:

- Correlation identifiers.
- Richer bounded diagnostics.
- Failure tracing and observability.

Earlier retained limitations:

- Same-sensor diagnostic classification across streams.
- Shared invalid-container and capacity reason code.
- Partial collection conflict and read-failure summaries.

### Enterprise Roadmap Status

Upon successful checkpoint verification:

- 204.13 Audit Findings Verification: closed.
- 204.14 Evidence Loop and Replanning Engineering: closed
  within the planned offline scope.
- Enterprise improvement and release stages: 2 of 20.
- Fully remediated original deduplicated engineering issues:
  0 of 22.
- ENG-001: partially remediated and open.

No new enterprise maturity score has been assigned.

### Next Stage

204.15 - API Security and Authorization Testing.

Primary issue:

ENG-002, P0.

Independent reviewer identified no outstanding technical
prerequisite beyond checkpoint creation.

Required additional HTTP scenarios:

- Unauthenticated POST creates no history.
- Viewer POST creates no history.
- Extra authority fields fail validation and create no history.
- Disabled investigations create no history.
- Throttled requests create no history.
- Busy execution-slot requests create no history.
- Viewer history access matches the intended role policy.
- Saved, unavailable and not_applicable history statuses
  are represented correctly over real HTTP/ASGI requests.

Preserve existing approved persistence, runtime, evidence
and synthetic-authority boundaries.

---

## 204.15 Work-in-Progress Handover

Date: 2026-12-07

Status: WIP BACKUP — NOT TECHNICALLY ACCEPTED.

Accepted baseline:
034119b5cd87b3ad7588d4e5e04e03d4c2f88fae

Accepted checkpoint: checkpoint-204.14.

### 204.15.1 API Security Inventory

Read-only inventory completed.

Verdict: READY_WITH_POLICY_DECISIONS.

- 18 inventory route entries.
- 11 protected API operations.
- Nine authenticated read operations.
- Two operator-only POST operations.
- Viewer and operator roles.
- X-API-Key authentication.
- No confirmed static authorization bypass.
- Actual protected HTTP verification remains required.

### Owner-Approved Policy Decisions

API-POL-01: RESOLVED.

Viewer and operator may read shared investigation history
through the existing list and detail endpoints.

Investigation execution remains operator-only.

No per-user ownership or tenant-isolation guarantee exists.

Verification: 204.15.3 and 204.15.6.

API-POL-02: RESOLVED FOR OFFLINE DEVELOPMENT.

Existing documentation endpoints remain public in the
supported offline development and demonstration scope.

Production documentation exposure policy is deferred
to 204.29.

Verification: 204.15.3.

### 204.15.2 API-Key Authentication and Configuration

Implementation completed by Codex.

Acceptance remains pending.

New test files:

- tests/unit/api_http_test_support.py
- tests/unit/test_api_http_authentication.py

New HTTP authentication cases: 25.

Cases cover:

- Missing, empty and incorrect API credentials.
- Overlong and case-modified credentials.
- Unsupported credential transport.
- Viewer and operator credential acceptance.
- Invalid and duplicate server key configuration.
- Public health behavior under invalid configuration.
- Expected security audit events.
- Credential disclosure and domain-write isolation.

Actual application routes and security dependencies
remain in use.

No production source or dependency changes.

### Execution Evidence

Last accepted full regression: 4296 passed in 25.54s.

New full-suite collection: 4321 tests.

New HTTP authentication cases passed: zero verified.

Existing schema and startup checks: 4 passed in 6.50s.

Codex sandbox limitations:

- Socket-pair send failed with EPERM.
- TestClient probe timed out.
- HTTPX ASGITransport fallback did not complete health.

No production defect was established by blocked probes.

Collected tests must not be represented as passed tests.

### Pending Acceptance Gates

1. Owner targeted ASGI regression: 25 cases.
2. Owner full offline regression: 4321 expected cases.
3. Exact tested-source identity verification.
4. Independent Claude Code review.
5. Required hardening, if identified.
6. Accepted handover and checkpoint creation.

### External References

- /workspaces/CityMind_204_15_1_Inventory.md
- /workspaces/CityMind_204_15_2_Implementation.md

### Current Enterprise Status

- 204.13: closed.
- 204.14: closed within planned offline scope.
- 204.15.1: inventory technically accepted.
- 204.15.2: implementation complete, verification pending.
- ENG-001: partially remediated, open.
- ENG-002: open.
- Enterprise roadmap: 2 of 20 completed.
- Production readiness: not established.
- Enterprise maturity scores: not reassessed.

This backup is a recovery snapshot, not an accepted
security checkpoint.

---

## Package 01 Candidate Handover

Date 2026-12-08. This entry supersedes the earlier WIP snapshot for current
Package 01 status. The historical records above describe their respective
checkpoints.

The candidate is on `wip/204.15.2-authentication`, with HEAD at
`e42ba51104b103c088f45ce0b59241aae7584f72`. The accepted 204.14
checkpoint is `034119b5cd87b3ad7588d4e5e04e03d4c2f88fae`.

### Execution evidence and disposition

| Scope | Evidence |
|---|---|
| Package 01A API security | The owner ran 218 actual HTTP/ASGI tests. All passed in 5.40 seconds. |
| Established offline regression | The owner ran `tests/unit tests/test_dashboard_auth.py` with warnings treated as errors. All 4,514 passed in 31.15 seconds. |
| Repository-wide collection | 4,636 cases collected, including cases outside the established offline regression. |
| Tested source identity | PASS, as verified by the owner for the tested source. |
| Package 01B packaging and CI | 143 targeted offline tests passed. Compose configuration, workflow YAML, shell syntax and staged import validations passed. The staged imports used the local Python environment. |
| Independent review | Claude Code returned `APPROVED_WITH_EXECUTION_GATES` based on static review and the execution evidence above. |

- **ENG-002 closed.** The executed ASGI suite and independent review cover
  authentication, authorization, validation, admission and persistence
  isolation. Shared viewer and operator history reads and public offline
  documentation retain the approved policies.
- **API-VAL-01 closed.** The anomaly POST endpoint rejects UTC conversion
  overflow before calling the detector. The executed regression verifies
  HTTP 422 with `{"detail":"Request validation failed"}` and preserves the
  investigation coordinator's rejection behavior.
- **ENG-003 open.** Both image builds, the container smoke and both hosted
  CI jobs still require execution evidence from the exact candidate commit.
  Production readiness remains unverified.

Review summary [CityMind Package 01 independent review](/workspaces/CityMind_Package_01_Claude_Review.md).

### Post-review P2-1 correction

The reviewed smoke script had SHA-256
`b502f70c4be997820157ea831903b76b4199b5788318adad287730346b59073c`.
The subsequent P2-1 correction adds `default_timeout=30` to the three
`AppTest.from_file` calls for the workspace, disabled demo and enabled demo.
Streamlit 1.68.0 supports this argument and applies it to runs without a
per-call override. Reversing those three substitutions reproduces the reviewed
script hash. The current [smoke script](../../scripts/smoke_containers.sh)
has SHA-256 `6bc6f6c73878083db6743245fb3b92a826d6281ada1aff2d5e2b709cf8e0673c`.
Bash syntax validation passed after the correction.

### Deferred independent-review backlog

| ID | Finding and follow-up |
|---|---|
| P3-1 | The HTTP regression exercises the lower UTC overflow boundary. Add the upper case `9999-12-31T23:59:59-14:00`, which also raises `OverflowError` during UTC conversion. |
| P3-2 | A malformed local cache timestamp outside the UTC range can cause a sanitized HTTP 500 on `GET /anomalies` and an error on the dashboard Overview page. API callers cannot write the cache. Consider skipping those records on cache read. |
| P3-3 | Standalone smoke can use stale images under the mutable `citymind-api:local` and `citymind-dashboard:local` tags. Build and smoke in one sequence and capture both image IDs. Digest linkage belongs to 204.26. |
| P3-4 | The in-process packaged demo smoke covers blocked mode, activation, quota reservation and a synthetic run. Expiry and quota exhaustion are covered by the offline suite. The shipped dashboard server binds to `0.0.0.0`, while the demo gate requires loopback. Keep the CDX-01 claim scoped to execution of packaged demo code. |
| P3-5 | Unpinned or partially pinned dependencies can resolve differently in CI. With `-W error`, a new upstream warning can fail a clean run. Dependency locking belongs to 204.26. |

### Hosted CI verification

The owner reported Docker daemon access in the owner terminal. Codespaces
free space recovered from 1.4 GB to 6.2 GB after cache cleanup, and
`pip check` passed. Local image builds were deliberately deferred to hosted
CI to conserve disk space.

The [CITYMIND CI workflow](../../.github/workflows/ci.yml) runs
**Python Quality Gate** and **Container Build and Smoke**. Both jobs are
configured for pushes to `main`, `enterprise-improvement` and
`wip/**`, pull requests without a target-branch filter, and manual
dispatch. A push of the candidate commit to
`wip/204.15.2-authentication` matches `wip/**`. Repository Actions
settings and protected-branch required checks still need owner confirmation.

The owner controls the commit and push. Verify the commit against the final
candidate manifest, capture both hosted job results and both built image
IDs, and retain the smoke output for that same commit before closing
ENG-003. Confirm both jobs are required checks before merging.

### Accelerated six-package release roadmap

The packages below group the existing enterprise stages in dependency order.

| Package | Stages | Scope |
|---|---|---|
| 01 | 204.15–204.16 | API security, authorization and validation, followed by container packaging, CI and release integrity. Hosted execution gates remain open. |
| 02 | 204.17–204.20 | Integrated offline agent execution, MCP and tool contracts, semantic retrieval and memory, and grounded evidence attribution. |
| 03 | 204.21–204.22 | Reproducible AI evaluation, agent benchmarks and adversarial testing. |
| 04 | 204.23–204.25 | Runtime budgets and recovery, persistence and provenance, and observability and correlation. |
| 05 | 204.26–204.29 | Network, provider and supply-chain security, readiness and performance, architecture simplification, and governance and deployment boundaries. |
| 06 | 204.30, 204.11, 204.12 | Independent enterprise re-audit, documentation and professional demo, then the owner-controlled v1.0.0 offline release. |
