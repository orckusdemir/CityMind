# CityMind 204.10A.8 — City Activation Management

Date: 2026-12-06
Status: OFFLINE TECHNICAL CLOSURE
Previous checkpoint: c0a917b

## Completed scope

- Process-local city activation manager.
- Izmir as the core city.
- Vienna and Barcelona as optional cities.
- Explicit activation and deactivation requests.
- Minimum activation duration: 120 minutes.
- Provisional maximum duration: 1440 minutes.
- UTC timestamp normalization.
- Deterministic session expiration.
- Duplicate activation protection.
- Clock rollback rejection.
- Thread-safe session management.
- No automatic activation or renewal.
- Existing provider license policy integration.

## Activation lifecycle

Optional cities start inactive.

Explicit activation creates a temporary offline session.
Sessions expire at their configured expiration timestamp.
Explicit manual deactivation is supported.

A new manager instance starts without previous sessions.

## Verification

- Targeted integration regression: 260 passed.
- Full offline regression: PASS.
- Network policy integrity: PASS.
- Runtime policy integrity: PASS.

## Operational boundaries

Synthetic offline sessions only.

Activation does not authorize network access,
live provider access or operational data usage.

The manager is not yet connected to Agent, API,
Dashboard or Provider Router execution paths.

Explicit request flags are not authentication.

Caller-supplied timestamps are intended for offline tests.
Production integration requires a trusted server clock.

Persistent activation state and quota accounting
are not implemented in this phase.

No new dependency or paid service was introduced.

## Next phase

204.10A.9 — Quota and Cost Management.
