# Changelog

Versions of the catalogue. A new object or a new classification raises the second number; refreshed light
curves or corrected notes raise the third.

## 1.1.0 (2026-12-21)

44 objects: one new object, light curves refreshed, notes brought up to date since version 1.0.2.

- New object: AT 2026aovk (IMTC-044), reported on 21 December 2026. A point source 2 arcsec from a faint galaxy
  seen through the disc of the Milky Way, at Galactic latitude -8.8 deg. Supernova candidate, one night of data.
- Archival images: where Legacy Surveys DR10 has no data (the Galactic plane), the DECaPS2 image of the same
  viewer is shown, with its own caption and credit.
- The light curves of all objects were downloaded again on 21 December 2026. AT 2026anjv gains a z-band point
  on 20 December.
- AT 2026anjr: light curve extended to 17 December 2026. The rise has stopped in g and the object is reddening. The
  notes and the article now favour a supernova over a tidal disruption event.
- AT 2026anja and AT 2026anjt: a superluminous supernova, proposed in the reports, now looks unlikely. The notes and
  the article say why.
- The light curves of all 43 objects were downloaded again early on 20 December 2026, with the nights up to
  19 December. The download of 15 December had missed the measurements of AT 2026anjh after 1 December.
- Notes brought up to date with the nights of 16 to 19 December. AT 2026anju has a third night and is still rising,
  AT 2026anlc, AT 2026anld and AT 2026anle were seen again, AT 2026anjn and AT 2026anjo are brightening, AT 2026anja
  is fading slowly, and a few nightly means quoted in the notes now include more visits.
- A few objects can now be refreshed on their own (`tools/sources/alerce_update_<date>.csv`).
- The peak magnitude is now chosen among the nightly means at 5σ or more, so that a shallow visit cannot set it.

## 1.0.2 (2026-12-15)

Same 43 objects and same light curves as version 1.0.1. Corrected notes.

- AT 2026anjb: its host is a known active nucleus. It is the X-ray source 5XMM J100148.9+030256, observed by
  XMM-Newton in 2015 and again by Chandra in 2019 (2CXO J100148.9+030255), and its DESI spectrum, at z = 0.800,
  is classified as a quasar in DESI DR1. The object is now described as probable variability of that nucleus,
  and the redshift of its host is the spectroscopic one. It had been reported on 14 December as a tidal
  disruption event candidate or a flare of an active nucleus; the report is reproduced unchanged.
- All 43 positions were searched on 15 December 2026 in 5XMM-DR15, XMMSL3.1, eRASS1 and the Chandra Source
  Catalog 2.2, with the XMM-Newton and Chandra observation logs (through HEASARC), in NED and in the public
  DESI spectra. No other object lies on a known X-ray source.
- AT 2026anjr: the notes give the X-ray coverage of the position (125 ks of XMM-Newton and 40 ks of Chandra,
  no source) and quote an older photometric redshift of the host, 0.29, beside the adopted 0.40.
- AT 2026anjt and AT 2026anju: the notes say that no archived XMM-Newton or Chandra pointing covers them.
- AT 2026ankv: the redshift that NED lists at the position of its host (0.281) is quoted; it agrees with the
  photometric value used so far.
- Data & Methods: the check for known active nuclei is described as it is now done, with its limits.
- AT 2026ankm replaces AT 2026anjb among the objects shown on the home page.

## 1.0.1 (2026-12-15)

Same 43 objects and same light curves as version 1.0.0.

- Later reports by the Lasair group recorded for AT 2026anjf, AT 2026anjq and AT 2026anjs (TNS reports 337095,
  337087 and 337088, received on 15 December 2026). They use the same Rubin identifiers, so no name is added.
- Numbers of the GOTO and ATLAS reports added to the entry of SN 2026ajpf.
- TNS status of the 43 objects read again on 15 December 2026 at 12:42 UT: no new classification.
- Acknowledgment requested by the Fink broker added to the credits of the Data & Methods page.
- The pages and `CITATION.cff` cite the Zenodo archive.

## 1.0.0 (2026-12-15)

First version.

- 43 objects reported to the Transient Name Server between 14 November and 15 December 2026, all from Rubin
  Observatory alerts: 9 on 14 November, 10 on 14 December and 24 on 15 December.
- 1 classified from a spectrum: SN 2026ajpf, Type Ia, z = 0.11 (GeminiClass, TNS Classification Report
  2026-4948). 42 unclassified candidates, 5 of them reported as possibly nuclear.
- Light curves as of 15 December 2026.
