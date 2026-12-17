#!/usr/bin/env python3
"""Download the Rubin light curves of the catalogue objects from the ALeRCE broker.

    python3 tools/fetch_photometry.py [--pause SECONDS] [--replace] [--only TNS_NAME ...] [--out FILE]

Reads   tools/sources/reports.csv                          (columns tns_name, dia_object_id)
Writes  tools/sources/alerce_lightcurves_<YYYYMMDD>.csv    (UTC date of the download)

One small request per object, with a pause between requests. Both the detections that triggered an alert and
the forced photometry are kept; build_catalog.py merges them, one measurement per visit. The file is written
only when every object has answered, so that a failed run never replaces a complete file by a partial one.
With --replace the older alerce_lightcurves_*.csv files are removed once the new one is complete (each
download holds the whole light curves, and the history is in the repository).

To refresh a few objects only, write them in an update file; build_catalog.py uses it for these objects until
the next complete download, which removes it:
    python3 tools/fetch_photometry.py --only 2026anjr --out tools/sources/alerce_update_<YYYYMMDD>.csv

Standard library only. No account or key is needed. Besides the object identifier, the only thing sent is a
generic User-Agent.
"""
import argparse, csv, datetime, glob, json, os, sys, time, urllib.error, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "tools", "sources")
API = "https://api-lsst.alerce.online/lightcurve_api/lightcurve"
USER_AGENT = "astro-research-script/1.0"
BANDS = set("ugrizy")
COLUMNS = ["oid", "kind", "mjd_tai", "band", "psf_flux_njy", "psf_flux_err_njy", "visit", "reliability", "ra_deg", "dec_deg",
           "extendedness", "ss_object_id"]


def fetch(oid, tries=3):
    """The ALeRCE light curve of one diaObjectId, as the decoded JSON answer."""
    url = API + "?" + urllib.parse.urlencode({"oid": oid, "survey_id": "lsst"})
    last = ""
    for attempt in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=90) as r:
                return json.loads(r.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, ValueError) as e:
            last = str(e)[:120]
            time.sleep(3 + 3 * attempt)
    raise RuntimeError(last or "no answer")


def band_of(record, answer):
    """Band letter of a measurement. ALeRCE gives it either as a letter or as a number with a band map."""
    b = record.get("band")
    for holder in (record, answer):
        m = holder.get("band_map") or {}
        if str(b) in m:
            return str(m[str(b)])
    return str(b)


def cell(x):
    return "" if x is None else x


def rows_of(oid, answer):
    out = []
    for kind, key in (("detection", "detections"), ("forced", "forced_photometry")):
        for s in answer.get(key) or []:
            band = band_of(s, answer)
            if band not in BANDS or s.get("mjd") is None or s.get("psfFlux") is None or s.get("psfFluxErr") is None:
                continue                         # unusable measurement: no band, date, flux or error
            det = kind == "detection"
            out.append([oid, kind, s["mjd"], band, s["psfFlux"], s["psfFluxErr"], cell(s.get("visit")),
                        cell(s.get("reliability")) if det else "", cell(s.get("ra")), cell(s.get("dec")),
                        cell(s.get("extendedness")) if det else "", cell(s.get("ssObjectId")) if det else ""])
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--pause", type=float, default=1.0, help="seconds between two requests (default 1)")
    ap.add_argument("--replace", action="store_true", help="remove the older light-curve files of tools/sources/ once the new one is written")
    ap.add_argument("--only", nargs="+", metavar="TNS_NAME", help="download these objects only (a test: nothing is written in tools/sources/ unless --out is given)")
    ap.add_argument("--out", help="output file (default tools/sources/alerce_lightcurves_<UTC date>.csv)")
    a = ap.parse_args()

    reports = list(csv.DictReader(open(os.path.join(SRC, "reports.csv"), encoding="utf-8")))
    if a.only:
        wanted = {n.replace("AT", "").replace("SN", "").strip() for n in a.only}
        reports = [r for r in reports if r["tns_name"] in wanted]
        if not reports:
            sys.exit("none of these names is in tools/sources/reports.csv")
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d")
    out = a.out or (None if a.only else os.path.join(SRC, f"alerce_lightcurves_{stamp}.csv"))

    rows, failed = [], []
    for k, rep in enumerate(reports):
        if k:
            time.sleep(a.pause)
        try:
            got = rows_of(rep["dia_object_id"], fetch(rep["dia_object_id"]))
        except RuntimeError as e:
            failed.append(rep["tns_name"])
            print(f"{rep['tns_name']:10s} no answer ({e})", flush=True)
            continue
        n_det = sum(1 for r in got if r[1] == "detection")
        last = max((float(r[2]) for r in got), default=None)
        print(f"{rep['tns_name']:10s} {n_det:4d} detections {len(got) - n_det:4d} forced" + (f"   last MJD (TAI) {last:.3f}" if last else "   nothing"), flush=True)
        if not n_det:
            failed.append(rep["tns_name"])       # every catalogue object has at least one detection: an empty answer is a failure
        rows += got

    if failed:
        sys.exit(f"incomplete: {', '.join(failed)}. Nothing was written; run again later.")
    if out is None:
        print(f"test finished: {len(rows)} measurements for {len(reports)} objects, nothing written")
        return
    tmp = out + ".part"
    with open(tmp, "w", newline="", encoding="utf-8") as g:
        w = csv.writer(g)
        w.writerow(COLUMNS)
        w.writerows(rows)
    os.replace(tmp, out)
    print(f"{len(rows)} measurements for {len(reports)} objects -> {os.path.relpath(out, ROOT)}")
    if a.replace and not a.only and not a.out:
        for older in glob.glob(os.path.join(SRC, "alerce_lightcurves_*.csv")) + glob.glob(os.path.join(SRC, "alerce_update_*.csv")):
            if os.path.abspath(older) != os.path.abspath(out):
                os.remove(older)
                print("removed", os.path.relpath(older, ROOT))


if __name__ == "__main__":
    main()
