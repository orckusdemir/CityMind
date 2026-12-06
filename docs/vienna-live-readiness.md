# CityMind - Vienna Live Provider Readiness

## Review Information

- Phase: 204.10A.3
- Review date: 2026-12-06
- Provider: vienna_municipality
- Security checkpoint: 339ee8f
- Usage: Non-commercial education and research

## Official Dataset

Dataset ID:
d9ae1245-158e-4d79-86a4-2d9b3defbedc

Catalogue:
https://data.europa.eu/data/datasets/d9ae1245-158e-4d79-86a4-2d9b3defbedc

The catalogue describes half-hourly updated
physical air pollution measurements.

CityMind retains its minimum proposed collection
interval of 120 minutes.

No new live measurement request was performed.

## License Review

General Vienna OGD policy:
https://digitales.wien.gv.at/ogd-nutzungsbedingungen/

General OGD license: CC BY 4.0

Additional reference:
Austrian GCOS Report 2025
https://wmo.gitlab.geosphere.at/gcos/gcos-website/reports/Austrian_GCOS_Report_2025.pdf

The GCOS report identifies CC BY-NC and
non-profit research limitations for the
Vienna atmospheric observation dataset.

The exact target CSV distribution license
has not been conclusively established.

Dataset-specific license status: UNVERIFIED

## Station Identity Research

Official reference:
https://www.wien.gv.at/spezial/luftguetebericht/anhang/messstellen-im-jahr-2025/

The official 2025 station table identifies
the following station codes:

| Code | Name |
|---|---|
| STEF | Stephansplatz |
| TAB | Taborstrasse |
| AKC | AKH |
| BELG | Belgradplatz |
| KE | Kaiser-Ebersdorf |
| GAUD | Gaudenzdorf |
| MBA | Hietzinger Kai |
| KEND | Kendlerstrasse |
| SCHA | Schafberg |
| JAEG | Hermannskogel |
| ZA | Hohe Warte |
| A23 | A23-Wehlistrasse |
| FLO | Gerichtsgasse |
| LOB | Lobau |
| STAD | Stadlau |
| LIES | Liesing-Gewerbegebiet |

These are reference codes from the 2025 report.
They are not a verified complete mapping of
the previously inspected 2026 CSV dataset.

STAD is confirmed as Stadlau.

The official catalogue documents NAME_KURZ
as a linking attribute for station metadata.

## Temporal Semantics

Official reference:
https://www.wien.gv.at/spezial/luftguetebericht/anhang/abkurzungen/

Confirmed general definitions:

- HMW: 30-minute average
- 1MW: one-hour average
- MW8: rolling eight-hour average
- TMW: daily average

The annual report defines timestamps using MEZ
and the end of the respective averaging interval.

The inspected CSV uses MESZ labels.

The annual report convention cannot be
automatically applied to the CSV distribution.

CSV UTC conversion: BLOCKED

## Outstanding Activation Requirements

- Confirm exact distribution license
- Confirm storage and redistribution rights
- Confirm CSV timezone semantics
- Confirm MW24 and interval endpoint semantics
- Confirm complete current station registry
- Confirm source missing-value marker definitions
- Implement central license enforcement
- Implement persistent request quota protection
- Perform controlled live verification

## Verified Offline Implementation

- Vienna unit tests: 350 passed
- Project-wide unit tests: 2184 passed
- End-to-end synthetic verification: PASS
- Runtime budget verification: PASS
- Audit attribution verification: PASS
- Provider access protection: PASS

## Readiness Decision

Offline development: PASS
Live activation: BLOCKED
Shared observation promotion: BLOCKED
Historical analysis: BLOCKED
Live alerts: BLOCKED
Persistent real-data storage: NOT APPROVED
Public redistribution: NOT APPROVED
Production deployment: NOT APPROVED

Proposed deferral:
Resolve activation requirements during
204.10A.5 Multi-Provider Data Adapter
and subsequent quota and security milestones.

This decision does not represent successful
live Vienna data integration.
