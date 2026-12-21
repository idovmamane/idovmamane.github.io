# IMTC data files

The Idov Mamane Transient Catalog (IMTC): 2026 Astronomical Transient Candidates from Rubin Observatory Data

Version 1.1.0 (2026-12-21) · 44 objects · light curves as of 2026-12-21

This file is written by `tools/build_site.py`; the same column descriptions appear on the
[Data & Methods](https://idovmamane.github.io/methods/#downloads) page.

| File | Content |
|---|---|
| `imtc_catalog.csv` | one row per object |
| `imtc_catalog.json` | the same, with the report remarks, host notes and classification credits |
| `imtc_photometry.csv` | every Rubin measurement of every object, one row per visit |
| `imtc_photometry_nightly.csv` | nightly inverse-variance weighted means per band: the points plotted on the site |
| `photometry/<tns_name>.csv` | per-object copy of the per-visit rows |

CSV files are UTF-8 with a header row and empty cells for missing values. Times are UTC unless a column name
says TAI. Magnitudes are AB, from difference-image PSF fluxes, and are not corrected for Galactic extinction.
Errors are 1-sigma and statistical only.

## Three levels of confidence

- **confirmed**: the object has a spectroscopic classification published on the TNS. The classification is the
  work of the team credited in `imtc_catalog.json` (`classification_credit`), not of this catalogue.
- **candidate**: the object was reported to the TNS and has no classification. Its `kind` is a short description,
  not a classification.
- **research hypothesis**: the `hypothesis` column is an unverified interpretation by the author.

## Columns of `imtc_catalog.csv`

| Column | Meaning |
|---|---|
| `imtc_id` | Identifier in this catalogue, in order of reception by the TNS |
| `designation` | Official TNS designation with its prefix (AT: unclassified; SN: classified supernova) |
| `tns_name` | TNS name without prefix |
| `status` | confirmed (spectroscopic classification published on the TNS) or candidate |
| `classification` | TNS object type, when classified |
| `redshift` | Redshift published on the TNS, when classified |
| `redshift_type` | How that redshift was obtained |
| `kind` | Short description used on the site; for candidates this is an interpretation, not a classification |
| `possibly_nuclear` | yes when reported under the TNS type NUC (coincident with a galaxy centre) |
| `ra_deg`, `dec_deg` | J2000 position in decimal degrees, as reported |
| `ra_hms`, `dec_dms` | The same position in sexagesimal form |
| `gal_l_deg`, `gal_b_deg` | Galactic longitude and latitude in degrees |
| `field` | Rubin deep-drilling field, or Wide survey |
| `discovery_utc`, `discovery_mjd` | Time of the first Rubin detection (UTC, and MJD in UTC) |
| `discovery_mag`, `discovery_mag_err` | AB magnitude of the first detection and its 1-sigma error |
| `discovery_filter` | Band of the first detection |
| `instrument` | Instrument, as named by the TNS |
| `at_type` | Type under which the object was reported (PSN: possible supernova; NUC: possibly nuclear) |
| `reporter`, `data_source` | Reporter and discovery data source, as recorded by the TNS |
| `tns_report_id`, `tns_received_utc` | Number of the TNS discovery report and time of reception (UTC) |
| `discovery_bibcode` | Bibliographic code of the TNS discovery report, when assigned |
| `internal_name`, `dia_object_id` | Rubin designation (LSST-AP-DO-…) and the diaObjectId it contains |
| `other_names` | Names given by other groups who reported the same object later |
| `n_alerts` | Number of Rubin alerts (detections) in the photometry file |
| `n_visits` | Number of exposures with a measurement (alerts plus forced photometry) |
| `n_nights` | Number of nights with at least one alert |
| `bands` | Bands with at least one measurement |
| `first_alert_utc`, `last_alert_utc` | Times of the first and last alerts (UTC) |
| `peak_mag`, `peak_band`, `peak_utc` | Brightest nightly mean so far, among those at 5σ or more: AB magnitude, band and time |
| `host_name` | Catalogued name of the likely host galaxy, when it has one |
| `host_sep_arcsec` | Angular offset between the transient and the host centre |
| `host_z`, `host_z_err`, `host_z_type`, `host_z_source` | Host redshift, its error, its kind (photometric or spectroscopic) and its source |
| `hypothesis` | Research hypothesis: an unverified interpretation |
| `tns_url`, `certificate_url` | Official TNS object page and discovery certificate |
| `status_checked_utc` | When the official status was last read from the TNS |
| `photometry_file` | Path of the per-visit photometry of this object |
| `lightcurve_as_of` | Date at which the photometry was downloaded |

## Columns of `imtc_photometry.csv` and `photometry/<tns_name>.csv`

| Column | Meaning |
|---|---|
| `tns_name`, `dia_object_id` | TNS name and Rubin diaObjectId |
| `visit` | Rubin visit (exposure) identifier |
| `band` | LSST band: u, g, r, i, z or y |
| `mjd_tai` | Mid-exposure time, MJD in TAI as distributed by Rubin |
| `utc` | The same time in UTC (TAI − 37 s) |
| `flux_njy`, `flux_err_njy` | Difference-image PSF flux and its 1-sigma error, in nJy |
| `snr` | Signal-to-noise ratio |
| `mag_ab`, `mag_err` | AB magnitude and error, when the signal-to-noise ratio is at least 3 |
| `limit_3sigma_mag` | 3-sigma upper limit (AB), when it is below 3 |
| `kind` | alert (the measurement triggered an alert) or forced (forced photometry at the object position) |
| `reliability` | Real/bogus score of the detection given by the Rubin pipeline, between 0 and 1 (alerts only) |
| `outlier` | 1 when the measurement is set aside as an outlier (see Methods): more than 5σ from the median of its night and band (nights of five visits or more), or a forced measurement more than five times brighter than any alert of the object in a visit that issued no alert; it is left out of the nightly mean |

## Columns of `imtc_photometry_nightly.csv`

| Column | Meaning |
|---|---|
| `tns_name` | TNS name |
| `night` | Date of the night (UTC date of its start in Chile) |
| `band` | LSST band |
| `mjd_utc`, `utc` | Weighted mean time of the measurements |
| `n_visits`, `n_alerts` | Number of exposures averaged, and how many of them triggered an alert |
| `n_rejected` | Number of exposures of that night and band left out of the mean as outliers |
| `flux_njy`, `flux_err_njy` | Inverse-variance weighted mean flux and its error, in nJy |
| `snr` | Signal-to-noise ratio of the mean |
| `mag_ab`, `mag_err` | AB magnitude and error, when the signal-to-noise ratio is at least 3 |
| `limit_3sigma_mag` | 3-sigma upper limit (AB), when it is below 3 |

## Sources and licence

The measurements come from the public alert stream of the NSF-DOE Vera C. Rubin Observatory, downloaded from
the ALeRCE broker; the official names, types and report numbers come from the Transient Name Server. Please
credit them as described on the [Data & Methods](https://idovmamane.github.io/methods/#credits) page, in particular:

- NSF-DOE Vera C. Rubin Observatory (2026), Legacy Survey of Space and Time Prompt Products, https://doi.org/10.71929/rubin/3020138
- NSF-DOE Vera C. Rubin Observatory (2026), Alert Production with the Vera C. Rubin Observatory, https://doi.org/10.71929/rubin/3019817
- SLAC National Accelerator Laboratory & NSF-DOE Vera C. Rubin Observatory (2025), The LSST Camera (LSSTCam), https://doi.org/10.71929/rubin/2571927

The catalogue compilation, the notes and the derived tables are released under the
[Creative Commons Attribution 4.0](https://creativecommons.org/licenses/by/4.0/) licence. The underlying
measurements remain under the terms of their providers. How to cite: see `CITATION.cff` at the root of the
repository, or the [Data & Methods](https://idovmamane.github.io/methods/#cite) page.
