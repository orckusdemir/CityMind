# CityMind - Izmir Controlled Live Verification

## Verification Metadata

- Phase: 204.10A.2
- Stage: 9 - Controlled Live Verification
- Verification date: 2026-12-06
- Environment: GitHub Codespaces
- Provider: izmir_municipality
- City: Izmir, Turkey
- Usage: Non-commercial research and development
- Base checkpoint: 8267467

## Network Verification

- HTTP status: 200
- Runtime tool calls: 1
- Automatic retries: 0
- Network duration: 5277 ms
- Pipeline duration: 5.311859 seconds
- Runtime deadline: 25 seconds
- Process timeout: 30 seconds
- Response size limit: 256 KiB
- Local cooldown gate: Passed
- Network audit events: 2
- Provider attribution: Passed
- Audit correlation: Passed

## Data Quality

- Total records: 18
- Accepted records: 18
- Valid records: 15
- Missing records: 3
- Invalid records: 0
- Quarantined records: 0
- Rejected records: 0
- Duplicate records: 0
- Conflicting records: 0
- Regions: 9
- Pollutants: 2
- Valid input ratio: 83.3333%
- Quality status: degraded

## Regional Observations

Observation date: 2026-12-03
Unit: micrograms per cubic meter

| Region | PM10 | SO2 |
|---|---:|---:|
| Cigli | 11 | Missing |
| Bayrakli | 13 | 10 |
| Sirinyer | 13 | 5 |
| Alsancak | Missing | 8 |
| Bornova | 21 | 4 |
| Guzelyali | 16 | 6 |
| Karsiyaka | 8 | 5 |
| Guzelbahce | Missing | 8 |
| Bergama | 13 | 8 |

## Pollutant Coverage

- PM10: 7 valid, 2 missing
- SO2: 8 valid, 1 missing

Missing observations were preserved as null values.
No missing observation was converted into zero.

## Provenance

- Requested date: 2026-12-06
- Observation date: 2026-12-03
- Retrieval timestamp: 2026-12-06T09:16:16.371117Z
- Source type: physical_measurement
- Averaging period: daily
- Exact measurement timestamp: unknown
- Exact station identity: unknown

Source URL:
https://openapi.izmir.bel.tr/api/ibb/cevre/havadegerleri/2026-12-06

## Freshness Assessment

The provider returned observations dated three calendar
days before the requested date.

The previous provider audit also returned observations
dated 2026-12-03.

The underlying cause of the publication delay remains
unverified.

- Historical analysis candidates: 15
- Live alert candidates: 0
- Valid observation freshness: unknown
- Missing observation freshness: unusable

The data must not be represented as real-time air quality.

## Resource Consumption

- LLM calls: 0
- LLM tokens: 0
- Retries: 0
- Agent steps: 0
- New cloud resources required: none
- Persistent observation storage: not enabled
- Temporary audit storage: enabled
- Local cooldown state: enabled

Cloud billing was not independently audited in this run.

## Regression Evidence

- Unit tests: 1834 passed
- Offline verification: passed
- Audit failure rejection: passed
- Controlled live verification: passed

## Known Limitations

- DNS rebinding protection is incomplete.
- Process timeout is not a production HTTP deadline.
- Local cooldown is not a distributed quota guard.
- Direct live invocation can bypass the shell cooldown.
- Shared schema provenance remains partially optional.
- Exact measurement time remains unverified.
- Provider publication delay remains unresolved.
- ChromaDB CVE findings remain open.
- One successful live request does not establish
  long-term provider reliability.

## Attribution

Data source: Izmir Metropolitan Municipality
Air Quality Measurement Data.

Dataset:
https://acikveri.bizizmir.com/dataset/hava-kalitesi-olcum-degerleri

License: CC BY 4.0 International
https://creativecommons.org/licenses/by/4.0/

Data was normalized and assessed by CityMind.
Missing measurements were preserved.

## Release Decision

Controlled development verification: PASS
Historical analysis integration: PASS
Real-time monitoring approval: NOT APPROVED
Production security approval: NOT APPROVED
