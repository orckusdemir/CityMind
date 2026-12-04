# CityMind Live Data Provider Audit

## 1. Audit Information

- Project: CityMind
- Phase: 12 - Dashboard and Deployment
- Extension: 204.10A - Multi-City Extension
- Milestone: 204.10A.1 - Live API Availability Audit
- Audit date: 2026-12-04
- Baseline commit: ff34bc1
- Environment: GitHub Codespaces
- Usage scope: Non-commercial education, research and portfolio

## 2. Objectives

- Discover accessible environmental data providers.
- Validate real-world data availability.
- Distinguish physical measurements from model estimates.
- Inspect schemas, units, timestamps and missing values.
- Identify data quality and licensing requirements.
- Preserve the existing security architecture.
- Avoid paid cloud and LLM operations.

## 3. Geographic Scope

| City | Country | Role |
|---|---|---|
| Izmir | Türkiye | Core city |
| Vienna | Austria | Optional city |
| Barcelona | Spain | Optional city |

Vienna and Barcelona must support independent activation
and suspension without disabling Izmir.

## 4. Open-Meteo CAMS Audit

Status: PASS - API availability

Endpoint:
https://air-quality-api.open-meteo.com/v1/air-quality

All three cities returned HTTP 200.

Supported fields observed:

- PM2.5
- PM10
- NO2
- O3
- SO2
- CO
- Dust

### Observed Model Values

Model valid time: 2026-12-04T11:00:00Z

All concentrations are expressed in micrograms per cubic meter.

| Pollutant | Izmir | Vienna | Barcelona |
|---|---:|---:|---:|
| PM2.5 | 9.4 | 28.0 | 19.1 |
| PM10 | 12.3 | 33.6 | 27.1 |
| NO2 | 11.0 | 19.2 | 49.6 |
| O3 | 66.0 | 30.0 | 19.0 |
| SO2 | 11.4 | 3.2 | 9.3 |
| CO | 183.0 | 407.0 | 254.0 |
| Dust | 0.0 | 0.0 | 0.0 |

These values are model estimates, not physical station
measurements.

Model valid time must not be confused with model run time.

## 5. OpenAQ Station Discovery

Status: PASS - Discovery

Endpoint:
https://api.openaq.org/v3/locations

Search radius: 25 km
Parameter: PM2.5

| City | Discovered sensor candidates |
|---|---:|
| Izmir | 5 |
| Vienna | 50 |
| Barcelona | 26 |
| Total | 81 |

The discovery radius does not represent municipal boundaries.

No sufficiently recent Izmir PM2.5 sensor was identified
within the inspected OpenAQ results.

This does not establish that Izmir has no active
physical monitoring stations.

## 6. Physical Sensor Freshness

Status: PASS - Two selected sensors

| City | Location ID | Sensor ID | PM2.5 |
|---|---:|---:|---:|
| Vienna | 3690023 | 12464444 | 34.1 |
| Barcelona | 2996392 | 10127402 | 26.5 |

Unit: micrograms per cubic meter.

Measurement time: 2026-12-04T12:00:00Z

Observed measurement age: approximately 49.5 minutes.

Both selected sensors were AirGradient community sensors.

They must not be classified as regulatory reference monitors.

Calibration and geographic representativeness were not
independently verified.

The sensor observations and CAMS estimates have different
timestamps and spatial characteristics. They do not constitute
a validated model accuracy comparison.

## 7. Izmir Official Data Provider

Status: PASS - Access and initial schema inspection

Endpoint template:

https://openapi.izmir.bel.tr/api/ibb/cevre/havadegerleri/{date}

Observed schema:

- OlcumTarihi
- BolgeId
- OlcumDegeri
- BolgeAdi
- GazId
- GazAdi

Observed results:

- Records: 18
- Region identifiers: 9
- PM10 records: 9
- SO2 records: 9
- Valid numeric values: 15
- Missing values: 3
- Invalid values: 0
- Duplicate keys within response: 0

Observed measurement date: 2026-12-03.

Outstanding verification:

- Measurement units
- Averaging periods
- Source timezone
- Publication schedule
- Dataset-specific licensing
- Storage and redistribution permissions

PM2.5 was not present in the inspected response.

## 8. Barcelona Official Data Provider

Status: PASS - Access and initial schema inspection

Endpoint:

https://analisi.transparenciacatalunya.cat/resource/tasf-thgu.json

Municipality filter: codi_ine='08019'

Observed results:

- HTTP status: 200
- Records inspected: 10
- Distinct station identifiers: 6
- Measurement date: 2026-12-03

Observed pollutants:

- NO
- NO2
- NOX
- SO2
- CO
- O3

Important schema fields:

- codi_eoi
- nom_estacio
- municipi
- contaminant
- unitats
- tipus_estacio
- data
- Hourly measurement fields

Implementation requirements:

- Preserve leading zeros in station identifiers.
- Expand hourly fields into individual observations.
- Normalize compatible measurement units.
- Preserve traffic and background station classifications.
- Treat absent hourly fields as missing data.
- Verify hour conventions and timezone before UTC conversion.

PM2.5 and PM10 coverage remains unverified in this sample.

## 9. Vienna Official Data Provider

Status: PASS - Access
Data quality status: REVIEW

Direct endpoint:

https://www.wien.gv.at/ma22-lgb/umweltgut/lumesakt-v2.csv

Dataset identifier:

d9ae1245-158e-4d79-86a4-2d9b3defbedc

Discovery sequence:

1. Legacy Austrian metadata API returned HTTP 404.
2. European data portal metadata returned HTTP 200.
3. Official short URL returned HTTP 301.
4. Direct CSV endpoint returned HTTP 200.

### CSV Characteristics

- Format version: Lumes v2.10
- Response size: 5090 bytes in initial CSV audit
- Encoding: CP1252
- Delimiter: semicolon
- Decimal separator: comma
- Structured column count: 26
- Multiple metadata and header rows
- Pollutant-specific timestamps
- Repeated pollutant names with different averaging periods

### Structured Schema Results

| Metric | Count |
|---|---:|
| Station candidates | 19 |
| Pollutant-period combinations | 11 |
| Inspected measurement fields | 209 |
| Valid numeric values | 85 |
| Missing values | 123 |
| Invalid values | 1 |
| Duplicate keys | 0 |
| Skipped rows | 0 |

Station candidates must be verified against the official
station registry before classification.

### Pollutant Coverage

| Pollutant | Period | Valid | Missing | Invalid |
|---|---|---:|---:|---:|
| PM2.5 | HMW | 12 | 7 | 0 |
| PM2.5 | MW24 | 13 | 6 | 0 |
| PM10 | HMW | 12 | 7 | 0 |
| PM10 | MW24 | 13 | 6 | 0 |
| NO2 | HMW | 10 | 9 | 0 |
| NOX | HMW | 10 | 9 | 0 |
| O3 | HMW | 5 | 14 | 0 |
| O3 | 1MW | 5 | 14 | 0 |
| SO2 | HMW | 3 | 15 | 1 |
| CO | HMW | 1 | 18 | 0 |
| CO | MW8 | 1 | 18 | 0 |

### Negative Measurement Investigation

- Station candidate: STAD
- Pollutant: SO2
- Raw value: -3,35
- Numeric value: -3.35
- Unit: micrograms per cubic meter
- Period: HMW
- Source timestamp: 04.12.2026, 13:30
- Source timezone label: MESZ
- Classification: NEGATIVE_VALUE

The cause of the negative measurement was not established.

The proposed adapter must preserve the original value,
classify it separately and exclude it from normal
concentration-based decisions.

### Outstanding Vienna Verification

- Meaning of the MESZ timestamp convention
- Official station identifiers and classifications
- Source quality marker definitions
- Dataset-specific license and attribution
- Storage and redistribution permissions

The HTTP Last-Modified header indicates file modification
time, not independently verified measurement freshness.

## 10. Provider Selection

| Provider | Proposed role | Status |
|---|---|---|
| Izmir Municipality | Official physical observations | Candidate |
| Vienna Open Data | Official physical observations | Candidate |
| Catalonia Open Data | Official physical observations | Candidate |
| Open-Meteo CAMS | Model estimates | Candidate |
| Open-Meteo Weather | Meteorological context | Candidate |
| OpenAQ / AirGradient | Supporting physical sensors | Candidate |
| Historical OpenAQ | Historical investigation | Candidate |
| AQICN | Excluded | Rejected |
| AccuWeather | Excluded | Rejected |

Candidate status does not constitute licensing approval
or production authorization.

## 11. Collection Policy

Confirmed project constraints:

- Non-commercial usage.
- Minimum routine collection interval: 120 minutes.
- Izmir remains the core city.
- Vienna and Barcelona are independently configurable.
- No automatic paid provider fallback.
- No continuously running paid cloud infrastructure.

Proposed provider-specific intervals:

| Provider | Interval | Requests per day |
|---|---|---:|
| Izmir Municipality | 24 hours | 1 |
| Vienna Open Data | 120 minutes | 12 |
| Catalonia Open Data | 24 hours | 1 |
| CAMS - three cities | 120 minutes | 36 |
| OpenAQ - two cities | 120 minutes | 24 |
| Total | | 74 |

Estimated 31-day total: 2294 requests.

This is a planning scenario, not an enforced quota.

Weather, pagination, retries, investigations and weighted
provider quota units are excluded.

Collection must remain on-demand and cache-aware.

## 12. Proposed Data Quality Policy

- Validate provider-specific schemas.
- Preserve source provenance.
- Normalize compatible units.
- Preserve averaging periods.
- Reject non-finite numeric values.
- Separate negative concentrations from valid observations.
- Preserve missing values without zero imputation.
- Quarantine unknown measurement formats.
- Detect duplicate observation identities.
- Prevent stale data from creating live alerts.
- Prevent unresolved timestamps from creating live alerts.
- Keep physical observations separate from model estimates.

Raw data retention is subject to verified storage permissions.

## 13. Licensing and Compliance

Dataset-specific licensing must be verified before enabling
persistent collection or public redistribution.

Required controls:

- Provider terms verification
- Non-commercial usage restrictions
- Source attribution
- Operation-specific storage permissions
- Operation-specific redistribution permissions
- Personal data protection
- License review records
- Fail-closed behavior for unverified operations

Public accessibility does not imply unrestricted reuse.

## 14. Security Requirements

Temporary audit scripts used bounded HTTP requests,
disabled automatic redirects and disabled automatic retries.

These scripts did not establish full compliance with the
existing centralized SecureHTTPClient security policy.

Permanent integration must use:

- Explicit provider host and path allowlists
- HTTPS enforcement
- Public IP validation
- Request timeouts
- Bounded response sizes
- Persistent quota enforcement
- Controlled retries
- Secret redaction
- Audit logging
- Provider-specific schema validation

No existing security control may be weakened to support
additional data providers.

## 15. Audit Resource Consumption

| Operation | Requests |
|---|---:|
| OpenAQ | 5 |
| Open-Meteo | 3 |
| Izmir Municipality | 3 |
| Catalonia Open Data | 1 |
| Vienna data and metadata discovery | 6 |
| Total HTTP requests | 18 |
| Azure operations | 0 |
| AWS operations | 0 |
| LLM operations | 0 |
| Database writes | 0 |

Counts cover the recorded audit operations.

No new Azure or AWS resources were provisioned.

GitHub Codespaces runtime remains subject to its own quota.

## 16. Audit Conclusion

API accessibility was demonstrated for all three cities.

Official physical observations, community sensor data and
model estimates provide complementary candidate sources.

The audit does not establish production readiness,
regulatory compliance or unrestricted data reuse.

Remaining blockers must be resolved before the corresponding
provider operations are enabled.

Next milestone:

204.10A.2 - Izmir Current Data Source Integration.
