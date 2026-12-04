# Izmir Municipality Provider Verification

## Verification Information

- Provider ID: izmir_municipality
- City ID: izmir
- Country: TR
- Review date: 2026-12-04
- Usage mode: non-commercial
- Provider status: integration candidate
- Production activation: disabled

## Official Dataset

https://acikveri.bizizmir.com/dataset/hava-kalitesi-olcum-degerleri

## API Endpoint

https://openapi.izmir.bel.tr/api/ibb/cevre/havadegerleri/{yyyy-MM-dd}

## License Verification

- License: CC BY 4.0 International
- License identifier: CC-BY-4.0
- Non-commercial use: permitted
- Commercial use under source license: permitted
- Commercial use under CityMind policy: disabled
- Copying and storage: permitted with license compliance
- Data transformation: permitted with license compliance
- Redistribution: permitted with attribution
- Attribution required: true
- Additional applicable terms must be respected.

Official license:
https://acikveri.bizizmir.com/tr/license

Terms of use:
https://acikveri.bizizmir.com/tr/terms-of-use

API resource metadata:
https://acikveri.bizizmir.com/tr/dataset/hava-kalitesi-olcum-degerleri/resource/6504d871-441f-4402-9279-975fe87fe5dc

## Measurement Semantics

Official municipal publications support:

- PM10 concentration unit: ug/m3
- SO2 concentration unit: ug/m3
- Published averaging period: daily
- Dataset update frequency: daily
- Historical dataset coverage: since 1996

Supporting sources:

https://eislem.izmir.bel.tr/tr/HavaDegerleri/26

https://izmir.bel.tr/tr/KorfezHavaVeGurultuDenetimi/22/99

The exact API timezone and daily aggregation boundaries
remain unverified.

The API date must be preserved as a source observation date.
Midnight must not be interpreted as an exact measurement
instant without additional evidence.

## Monitoring Network

The municipality reports nine fixed stations and
one mobile monitoring station.

PM2.5 measurement capabilities are reported for:

- Alsancak
- Cigli
- Bergama
- Mobile monitoring station

Current PM2.5 availability through the selected API
has not been established.

## Proposed Collection Policy

- Minimum collection interval: 120 minutes
- Proposed municipality interval: 1440 minutes
- Proposed requests per collection cycle: 1
- Automatic retries during initial integration: 0
- Collection mode: on-demand
- Paid fallback: disabled
- Persistent quota enforcement: pending

The proposed interval is not yet implemented.

## Data Quality Requirements

- Preserve original observation dates.
- Preserve source region identifiers.
- Validate pollutant identifiers and names.
- Preserve missing measurements.
- Reject non-finite numeric values.
- Separate negative concentrations.
- Detect duplicate observations.
- Never substitute PM10 for PM2.5.
- Prevent unresolved timestamps from triggering live alerts.

## Attribution

Source: Izmir Metropolitan Municipality,
Air Quality Measurement Data.

License: CC BY 4.0 International.

License URL:
https://creativecommons.org/licenses/by/4.0/

Data transformations must be disclosed.

## Remaining Verification

- Exact API timezone
- Daily aggregation start and end times
- Publication time
- Measurement completeness criteria
- Provider-specific API request limits
- Exact region-to-station mapping

## Conclusion

The published license supports the intended
non-commercial CityMind usage.

Official municipal documentation supports daily PM10
and SO2 concentration interpretation.

Unresolved measurement semantics must remain explicit.

Live alert authorization remains disabled.

No new live data API requests were required
for this documentation review.
