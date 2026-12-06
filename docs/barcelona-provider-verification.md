# CityMind - Barcelona Provider Verification

## Provider Information

- Phase: 204.10A.4
- Review date: 2026-12-06
- Provider ID: catalonia_xvpca
- City ID: barcelona
- Country code: ES
- Municipality code: 08019
- Dataset ID: tasf-thgu
- Source type: physical_measurement
- Usage: non-commercial education and research

## Official Source

Endpoint:
https://analisi.transparenciacatalunya.cat/resource/tasf-thgu.json

Dataset catalogue:
https://analisi.transparenciacatalunya.cat/ca/Medi-Ambient/Qualitat-de-l-aire-als-punts-de-mesurament-autom-t/tasf-thgu/data

The dataset contains hourly measurements
from automatic XVPCA monitoring stations.

The official documentation describes historical
coverage from 1991 through the previous day
and daily dataset updates.

## License Review

The dataset catalogue refers users to
the official open data terms of use.

License reference:
https://web.gencat.cat/en/generalitat/dades-indicadors/dades-obertes/llicencies

Open Licence for the Use of Information - Catalonia

Applicable requirements include:

- Source attribution
- Source update date disclosure
- Preservation of information meaning
- Respect for dataset-specific conditions
- No sublicensing of source data
- No unauthorized institutional logo usage

CityMind remains non-commercial.

Source data licensing must remain separate
from the CityMind software license.

Proposed attribution:
Generalitat de Catalunya - XVPCA
Dataset tasf-thgu

The applicable department and actual source
update date must be included where required.

## Previous Provider Audit

Audit date: 2026-12-04

- HTTP status: 200
- Response format: JSON
- Municipality code: 08019
- Sample records: 10
- Station candidates: 6
- Pollutant identifiers: 6
- Response size: 3862 bytes
- Returned observation date: 2026-12-03

The sample is not proof of complete pollutant
or station coverage.

No new measurement API request was performed
during this documentation review.

## Measurement Structure

Key fields:

- codi_eoi
- nom_estacio
- codi_ine
- municipi
- data
- contaminant
- magnitud
- unitats
- h01 through h24

Municipality identifiers must remain strings
to preserve leading zeros.

Missing hourly fields must not become zero.

## Proposed Security Policy

- Exact HTTPS host and resource path
- Fixed municipality restriction
- Application-generated query parameters
- No arbitrary user-supplied query expressions
- Maximum response size: 256 KiB
- Initial query record limit: 100
- Automatic retries: 0
- Redirect following: disabled
- Minimum collection interval: 120 minutes
- Default real provider access: blocked

These are CityMind policies, not verified
provider-specific quota limits.

## Outstanding Verification

- Exact hourly timestamp convention
- Meaning of h24 and date rollover
- Timezone and daylight-saving handling
- Source quality marker semantics
- Pollutant magnitude code mapping
- Stable station identity validation
- Complete pollutant coverage
- Deterministic query ordering
- Provider-specific request limits
- Dataset-specific license exceptions

## Integration Decision

Synthetic offline development: APPROVED
Controlled live verification: PENDING
Persistent real-data storage: NOT YET APPROVED
Public redistribution: NOT YET APPROVED
Live alerts: DISABLED
Production deployment: NOT APPROVED
