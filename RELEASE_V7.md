# RainForecast Indonesia V7 — Baseline final

Frontend commit: ec5daf47590d702f29a1d3a0aefb70ec3e593f5b

## Scope
GitHub Pages static application, direct HTTPS Open-Meteo access, national 2.5-degree sampling overview, detail grid centered on API responses, interactive calendar/timeline, CSV/XLSX/GeoJSON and raw API JSON export.

## Data contract
- Hourly precipitation is the preceding-hour total in mm, not a rate. Aggregation sums non-overlapping hours with explicit UTC and local interval boundaries.
- Missing or invalid values are not converted to zero.
- Overview sampling is not native model grid data and is excluded from detail exports.
- Grid boundaries are nominal/midpoint visual approximations unless native geometry is verified.
- Forecast horizon and archive coverage depend on provider/model/run. Hourly API output can include interpolation.
- Response retrieval time and cache origin are recorded; no silent model substitution.

## Verification performed
- JavaScript syntax checked on the committed HTML.
- 13 isolated data-contract tests passed: timestamp parsing, coordinates, unit, UTC, 3h/6h totals, rejection of malformed/negative/duplicate values, NoData, calendar dasarian/month.
- Export-handler tests with controlled sample data: CSV creation, matching GeoJSON values, XLSX ZIP entries and numeric cells, excluding unretrieved placeholders.
- Retry-policy tests with controlled responses: transient recovery, HTTP 400/429 no blind retry, fresh and stale exact-query cache, cooldown.

## Verification still required
Live website publication, visual testing across browsers and devices, real API connectivity and all model/run combinations, independent native-grid comparison, opening exported XLSX in Excel/QGIS and forecast accuracy against observations. The test environment could not access the public site or API endpoint. No guarantee of uninterrupted service, native grid coverage, or zero errors.

Treat this commit as the V7 baseline; changes should be separately versioned and tested. This is not a Git tag or repository protection setting.
