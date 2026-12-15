# Idov Mamane Transient Catalog (IMTC)

Supernova candidates and other transients found in the public alert stream of the
[Vera C. Rubin Observatory](https://rubinobservatory.org/) and reported to the IAU
[Transient Name Server](https://www.wis-tns.org/) (TNS) by Idov Mamane, independent researcher.

**Site: <https://idovmamane.github.io/>**

<!-- status:start -->
Version 1.0.1 (2026-12-15): **43 objects** reported, **1 classified** from a spectrum (SN 2026ajpf, SN Ia), **42 unclassified** candidates. Light curves as of 2026-12-15. DOI: [10.5281/zenodo.25240258](https://doi.org/10.5281/zenodo.25240258).
<!-- status:end -->

> An "AT" designation means that an object has been reported, not that its nature is known. Only a
> spectrum can classify a transient, and I do not take spectra. Interpretations are labelled as research
> hypotheses and may be wrong. The catalogue has not been peer reviewed.

## Three levels of confidence

| Level | Meaning | Where |
|---|---|---|
| **Confirmed** | Classified from a spectrum, on the TNS. The classification is the work of the team credited on the object page. | `status`, `classification` |
| **Candidate** | Reported to the TNS, not classified. | `status` |
| **Research hypothesis** | My reading of the data: unverified. | `hypothesis` |

## What is in this repository

| Path | Content |
|---|---|
| `data/` | The catalogue (CSV and JSON) and the photometry, per visit and as nightly means. Columns are described in [`data/README.md`](data/README.md). |
| `index.html`, `discoveries/`, `objects/`, `atlas/`, `research/`, `methods/`, `certificates/`, `about/` | The site, as generated. GitHub Pages serves the repository as it is. |
| `assets/` | Style sheet, scripts, fonts and archival images of the fields. |
| `tools/` | The scripts that build the data files and the pages. |
| `tools/sources/` | Their inputs: the list of reports, each discovery report as submitted, the official status read from the TNS, the notes, and the light curves downloaded from ALeRCE. |
| `tools/content/` | The texts of the Research, Data & Methods and About pages. |
| `CITATION.cff`, `.zenodo.json` | Citation and archive metadata, generated with the pages. |

## Rebuilding and updating

Python 3.12 or later. Standard library only: there is nothing to install.

```sh
python3 tools/update.py --offline     # rebuild the data files and the pages from tools/sources/
python3 tools/update.py               # first download fresh light curves, and images for new objects
python3 -m http.server 8000           # then look at http://localhost:8000/
```

`update.py` runs these steps in order and stops at the first failure:

| Step | Script | Reads | Writes |
|---|---|---|---|
| 1 | `fetch_photometry.py` | ALeRCE light-curve API, one request per object | `tools/sources/alerce_lightcurves_<date>.csv` |
| 2 | `update_tns_status.py` | the public TNS catalogue (daily CSV) | `tools/sources/tns_status.json` |
| 3 | `build_catalog.py` | `tools/sources/` | `data/` |
| 4 | `fetch_finders.py` | Legacy Surveys sky viewer, objects without an image only | `assets/img/finders/` |
| 5 | `build_site.py` | `data/`, `tools/content/`, `tools/site_config.json` | the pages, `data/README.md`, `CITATION.cff`, `.zenodo.json` |

Step 2 runs only when it is given a catalogue file or a name. The TNS asks every program to identify
itself, so the script needs a name and never invents one:

```sh
python3 tools/update.py --tns-file tns_public_objects.csv.zip     # a file downloaded beforehand
python3 tools/update.py --tns-name "Your Name"                    # or set TNS_MARKER_NAME
```

It refreshes the prefix, the type, the redshift, the names given by other groups and the bibliographic
codes, and lists what a person has to check: the credits of a new classification are copied by hand from
the TNS object page.

Nothing is published by these scripts. The same update can be started from the Actions tab
(`Update catalogue`, manual trigger): it pushes the result to a branch for review, never to `main`.

### Adding an object

Reporting stays a manual step: each candidate is examined and its report is reviewed before it is sent. Once
the TNS has accepted the report and given a name, one command files it in `tools/sources/`:

```sh
python3 tools/add_object.py --name 2026abcd --dia-object-id 171300000000000000 --field ELAIS-S1 \
        --report-id 337100 --received "2026-12-16 02:10:11" --form report.json \
        --kind "Supernova candidate" --summary "One or two sentences on what the light curve shows."
python3 tools/update.py
```

`report.json` is the report as submitted, in the layout of the files of `tools/sources/forms/`. The command
adds a row to `reports.csv`, stores the report and creates the entry of `notes.json`; what is known of the
host and, if there is one, the research hypothesis are then written there by hand. Read the object page
before committing.

### Releasing a version

1. Set the version and the date in `tools/sources/release.json` and describe the changes in `CHANGELOG.md`.
2. Run `python3 tools/update.py`, check the pages, commit and tag (`v1.1.0`).
3. Publish a GitHub release. The repository is linked to Zenodo: each release is archived there with the
   metadata of `.zenodo.json` and receives a DOI of its own.
4. Add that DOI to `version_dois` in `tools/sources/release.json` and rebuild: the pages and `CITATION.cff`
   then cite it. The DOI that stands for all versions (`zenodo_doi` in `tools/site_config.json`) does not change.

### Preview image and custom domain

`assets/img/og.png` is the image shown when a link to the site is shared. It is a 1200 × 630 screenshot of
`og.html`, to be taken again when the title or the address changes, for example with a local server running:

```sh
chrome --headless=new --user-data-dir="$(mktemp -d)" --hide-scrollbars --window-size=1200,630 \
       --screenshot=assets/img/og.png http://localhost:8000/og.html
```

To serve the site from a domain of your own, set `custom_domain` in `tools/site_config.json` and rebuild:
every absolute address changes and the `CNAME` file that GitHub Pages expects is written.

## How the site is made

No framework and no build dependency. `tools/build_site.py` writes static HTML; the charts are inline SVG
drawn by `tools/charts.py` and can be read without JavaScript, with a table under each of them. Four small
scripts add the tooltips, the table filters, the light and dark themes and the interactive map
([Aladin Lite](https://aladin.cds.unistra.fr/AladinLite/), loaded on the Sky Atlas page only). No cookies, no
analytics; the fonts are served from this repository.

How the candidates are found, and what is checked before a report, is described on the
[Data & Methods](https://idovmamane.github.io/methods/#search) page. I review each batch of reports before
submission and I am responsible for their content and for the content of this site.

## Citing

See [`CITATION.cff`](CITATION.cff) (GitHub shows it under "Cite this repository") or the
[Data & Methods](https://idovmamane.github.io/methods/#cite) page. For an individual object, please also cite
its TNS discovery report and, when it has been classified, the classification report of the team who took the
spectrum. The photometry is Rubin Observatory data: please cite the Rubin references listed in
[`data/README.md`](data/README.md).

## Corrections and contact

Corrections, classifications and doubts about a candidate are welcome: please open an issue.

## Licence

Catalogue, notes, figures and texts: [CC BY 4.0](LICENSES/CC-BY-4.0.txt). Scripts: [MIT](LICENSES/MIT.txt).
Fonts and archival images belong to their authors and are redistributed under their own terms. Details in
[`LICENSE`](LICENSE). Credits for the data and services this work relies on are on the
[Data & Methods](https://idovmamane.github.io/methods/#credits) page.
