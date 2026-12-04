# CITYMIND — Cloud Cost Management

## 1. Objective

Minimize Azure resource consumption and avoid
unnecessary student credit usage.

CITYMIND uses a read-only, fail-closed cost auditing
architecture rather than an autonomous cloud
spending enforcement platform.

## 2. Implementation

| Script | Responsibility |
|---|---|
| cloud_health_check.py | Infrastructure health and security |
| cloud_cost_guard.py | Cost policy and decision aggregation |
| cloud_quota_metrics.py | Monthly platform usage estimates |
| cloud_billing_evidence.py | Reported billing record validation |

## 3. Security Controls

- Azure for Students subscription verification
- Spending Limit verification
- Monthly EUR 1 budget verification
- Budget email alert configuration verification
- Subscription resource inventory validation
- Container Registry configuration validation
- Container Registry storage usage validation
- Container Apps configuration validation
- Monthly CPU, memory and HTTP usage estimation
- Reported billing evidence validation
- Fail-closed error handling

## 4. Quota Policy

For monitored usage ratios:

- Below 50 percent: PASS
- At least 50 percent: WARNING
- At least 75 percent: BLOCK

These are conservative project safety thresholds,
not Azure billing limits.

WARNING and BLOCK deny demo authorization.

## 5. Verification Results

Validation date: 2026-12-04
Validation time: 10:03 UTC

### Infrastructure

- Cloud health checks: 23/23 PASS
- Expected Azure resources: 8
- Unexpected resources: 0
- Missing resources: 0

### Cost Guard

- Total checks: 19
- Passed: 17
- Warnings: 0
- Blocked: 2
- Demo allowed: false
- Exit code: 1, expected fail-closed behavior

### Offline Security Tests

| Test suite | Passed |
|---|---:|
| Cloud health | 10 |
| Quota metrics | 20 |
| Cost guard | 35 |
| Billing evidence | 28 |
| Total | 93 |

### Reported Usage

| Metric | Usage | Reference quota |
|---|---:|---:|
| Estimated CPU seconds | 2610 | 180000 |
| Estimated memory GiB-seconds | 5220 | 360000 |
| Platform HTTP requests | 1410 | 2000000 |
| ACR free registry unit-days | 0.48233 | 31 |
| ACR storage bytes | 473896556 | 107374182400 |

Reported billing cost: EUR 0.00

Billing records examined: 7

Positive-cost records: 0

## 6. Operational Commands

Run a read-only infrastructure audit:

    python scripts/cloud_health_check.py

Run the complete read-only cost audit:

    python scripts/cloud_cost_guard.py

Run offline security tests:

    python -m pytest \
        tests/test_cloud_health_check.py \
        tests/test_cloud_quota_metrics.py \
        tests/test_cloud_cost_guard.py \
        tests/test_cloud_billing_evidence.py -q

## 7. Architecture Decisions

- No Azure Automation deployment.
- No additional Azure resource providers registered
  for cost automation.
- No Azure persistent storage deployment.
- Existing private Azure applications remain stopped.
- Functional demonstrations use local Docker.
- Public demonstrations will use sanitized data.
- Other Azure projects are not automatically modified.

## 8. Known Limitations

- Platform metrics are not exact billing measurements.
- Billing records may arrive late.
- Free service entitlement is not fully verified.
- ACR monthly reference quota is currently fixed at 31.
- Budget alerts do not enforce a hard spending cap.
- Email delivery has not been independently tested.
- Proactive quota email notifications are not implemented.
- Independent automated container shutdown is not implemented.
- Demo session enforcement is not implemented.
- Cost Guard is manually invoked and does not
  continuously monitor Azure.
- Cost Guard cannot prevent direct Azure Portal actions.
- Zero future spending cannot be guaranteed.

The remaining two BLOCK checks are intentionally
retained to prevent unsupported demo authorization.

## 9. Release Status

Read-only cloud cost auditing: verified.

Autonomous cloud spending enforcement: not implemented.

Production release: not approved.
