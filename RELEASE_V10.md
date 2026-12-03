# RainForecast Indonesia V10 — Capability-aware menus
Updated 2026-12-03.

## Official data explorer
The available run, time start/end, duration, and UTC/WIB/WITA/WIT labels are derived from the published manifest. Only complete multiples of the stored 6-hour intervals are selectable; no 1-hour or 3-hour values are invented. A separate CSV export for the selected point and selected interval is available, along with base-interval point CSV, full-grid CSV and GeoJSON, binary and JSON metadata. Exports include model, initialization, interval bounds, source checksum and processing time. Latest processed model run only; not a full archive of the original provider.

## Open-Meteo explorer
The model and source selection control nominal forecast horizons, archive date limits, single-run cycle choices, quick durations, and interval labels. ACCESS-G is archive-only. Single-run HRES is limited to 10 days. Returned point data coverage is shown when available; nominal date limits are not a guarantee of actual data. Date bounds are based on UTC for the UTC API request. Model changes that shorten the selected period are explicitly indicated. Hourly aggregation can use provider-interpolated data; calendar dasarian and monthly intervals can be partial.

## Verification
- JavaScript syntax passed for both pages.
- Official menu tests passed with the stored ECMWF manifest: 24h, 60 intervals, WIB, last interval, no oversized duration, remaining run, custom 30h, UTC.
- Open-Meteo config tests passed: GFS 24h, beyond horizon rejected, HRES run limit, GEM 06Z rejected and 00Z allowed, BOM archive constraints.
- Official first extraction and binary checksums were verified in V9 (see OFFICIAL_SOURCES.md).
- Direct public website and live Open-Meteo API could not be verified in this session. Browser UI/export interaction and all model endpoint combinations remain unverified.
- Only official GFS/IFS 0.25° are integrated directly. Source GRIB products may have finer temporal steps than the stored 6h product; other sources use Open-Meteo. Forecast values are not calibrated to observed rainfall.

Documentation: https://open-meteo.com/en/docs ; https://open-meteo.com/en/docs/historical-forecast-api ; https://open-meteo.com/en/docs/single-runs-api ; https://confluence.ecmwf.int/spaces/DAC/pages/272310539/
