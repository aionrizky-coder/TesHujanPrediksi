# RainForecast V9 — Official data sources

## Operational extraction paths
- NOAA GFS 0.25°: NOAA/NCEP public AWS data, APCP surface GRIB2 message range; six-hour accumulated intervals, no Open-Meteo.
- ECMWF IFS 0.25°: ECMWF Open Data tp GRIB2 using ecmwf-opendata; six-hour accumulation, 00/12Z nominal 360h, 06/18Z nominal 90h.
- Run 2026-12-03 00Z: GitHub Actions run 47091195403 completed successfully. Published 193 × 81 centers, 94–142E, 12S–8N.
- GFS 1,000,512 valid values; IFS 936,896 valid and 1,084 NaN. Both stored binary SHA-256 checksums independently matched their manifests.
- Publication reads current validated files via raw.githubusercontent.com; every browser verifies SHA-256 before displaying data. No live per-grid requests to Open-Meteo for the official module.

## Source catalog (other adapters not yet implemented)
| Model | Official access | Status |
| --- | --- | --- |
| GFS | https://registry.opendata.aws/noaa-gfs-bdp-pds/ and https://nomads.ncep.noaa.gov/ | Implemented, first extraction verified |
| IFS / AIFS | https://www.ecmwf.int/en/forecasts/datasets/open-data | IFS 0.25 implemented; AIFS and 0.1-degree IFS not yet integrated |
| ICON | https://opendata.dwd.de/weather/nwp/icon/ | Requires separate native-grid adapter |
| GEM / GDPS | https://eccc-msc.github.io/open-data/msc-data/nwp_gdps/readme_gdps_en/ | Requires separate GDPS adapter |
| GSM | https://www.wis-jma.go.jp/cms/gsm/ | Requires verification of product access and terms |
| UKMO | https://registry.opendata.aws/met-office-global-deterministic/ | Requires separate grid/variable adapter |
| ARPEGE | https://www.data.gouv.fr/dataservices/api-modele-arpege | Requires access/credentials as applicable |
| GRAPES | CMA | Direct source not yet verified |
| AIGFS | https://nomads.ncep.noaa.gov/ | Requires separate NOAA AIGFS adapter |
| ACCESS-G | BOM | Direct source not yet verified |

## Limitations
The new official module currently exposes the latest successfully processed fixed run of each supported model. Its native *distributed* 0.25° grid is not the original computational grid of every model. Six-hour accumulations only; no artificial 1-hour/3-hour values. Other models continue through the existing Open-Meteo interface, subject to quota and availability. Public web rendering and CSV/GeoJSON download interaction still need live browser verification. The data processing is scheduled four times daily; GitHub schedules may be delayed, and data providers may fail or change formats. A successful previous run remains visible with its actual initialization time, not relabeled as new. Model output correctness is not validation against gauges. This application is not a substitute for official warnings.
