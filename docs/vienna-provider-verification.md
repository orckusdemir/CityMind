# CityMind - Vienna Provider Verification

## Verification Information

- Phase: 204.10A.3
- Review date: 2026-12-06
- Provider ID: vienna_municipality
- City ID: vienna
- Country code: AT
- Usage: non-commercial research and education
- Source type: physical_measurement

## Official Data Source

Provider: City of Vienna, MA 22

Endpoint:
https://www.wien.gv.at/ma22-lgb/umweltgut/lumesakt-v2.csv

Dataset identifier:
d9ae1245-158e-4d79-86a4-2d9b3defbedc

European data catalogue:
https://data.europa.eu/data/datasets/d9ae1245-158e-4d79-86a4-2d9b3defbedc

## License Verification

Official usage terms:
https://digitales.wien.gv.at/ogd-nutzungsbedingungen/

General OGD license: CC BY 4.0
Dataset-specific exceptions: CC BY-NC 4.0

Exact license of the target CSV dataset:
UNVERIFIED

Required attribution:
Datenquelle: Stadt Wien - data.wien.gv.at

Synthetic offline development: ALLOWED
Persistent real-data storage: NOT APPROVED
Public redistribution: NOT APPROVED
Commercial usage by CityMind: DISABLED

## Previous Provider Audit

Audit date: 2026-12-04

- HTTP status: 200
- Response format: CSV
- Format version: Lumes v2.10
- Encoding observed: CP1252
- Delimiter: semicolon
- Decimal separator: comma
- Response size: 5090 bytes
- Station candidates: 19
- Pollutant fields: 209
- Valid values: 85
- Missing values: 123
- Invalid values: 1

These results describe a previous sample and are
not guarantees of the current provider response.

## Measurement Semantics

Official reference:
https://www.wien.gv.at/spezial/luftguetebericht/anhang/abkurzungen/

Confirmed general measurement definitions:

- HMW: 30-minute average
- 1MW: one-hour average
- MW8: rolling eight-hour average

MW24 is interpreted provisionally as a 24-hour average.
The CSV-specific definition remains to be verified.

The official annual report uses MEZ timestamps
representing the end of the averaging period.

The inspected CSV contained MESZ labels.
CSV-specific timezone semantics remain unverified.

## Pollutant Mapping

| CSV identifier | CityMind identifier |
|---|---|
| PM25 | pm25 |
| PM10 | pm10 |
| NO2 | no2 |
| NOX | nox |
| O3 | o3 |
| SO2 | so2 |
| CO | co |

The previous CSV sample used micrograms per cubic
meter for most pollutants and milligrams per cubic
meter for CO.

CO conversion factor: 1000
Target unit: micrograms per cubic meter

Units must be validated before conversion.

## Proposed Collection Policy

- Minimum request interval: 120 minutes
- On-demand collection only
- Automatic retries: 0
- Maximum requests per verification: 1
- Redirects: disabled
- Paid fallback: disabled
- Live alerts: disabled

Provider-specific request quotas remain unverified.

## Outstanding Verification

- Exact dataset license
- CSV-specific timezone convention
- Measurement timestamp representation
- Averaging period endpoint semantics
- MW24 definition
- Stable station identifier mapping
- Provider request limits

## Integration Decision

Synthetic offline implementation: APPROVED
Controlled real-data verification: PENDING
Persistent storage: NOT APPROVED
Public redistribution: NOT APPROVED
Live alerts: NOT APPROVED
Production deployment: NOT APPROVED
