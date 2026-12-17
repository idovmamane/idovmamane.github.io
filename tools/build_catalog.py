#!/usr/bin/env python3
"""Build the IMTC data files from the sources kept in tools/sources/.

    python3 tools/build_catalog.py

Reads   tools/sources/reports.csv              one row per object reported to the TNS
        tools/sources/forms/<tns_name>.json    the discovery report as submitted
        tools/sources/tns_status.json          official TNS status (prefix, type, redshift, credits)
        tools/sources/notes.json               curated notes (summary, host, hypothesis)
        tools/sources/alerce_lightcurves_*.csv Rubin alert photometry downloaded from ALeRCE (latest file)
        tools/sources/alerce_update_*.csv      the same for a few objects only, downloaded later (optional)
        tools/sources/release.json             version number and date of the catalogue
Writes  data/imtc_catalog.csv, data/imtc_catalog.json
        data/imtc_photometry.csv               one row per Rubin visit
        data/imtc_photometry_nightly.csv       nightly weighted means per band
        data/photometry/<tns_name>.csv         per-object copy of the per-visit rows

Standard library only. Nothing is downloaded here.
"""
import csv, datetime, glob, json, math, os, statistics, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "tools", "sources")
DATA = os.path.join(ROOT, "data")
TAI_MINUS_UTC = 37.0 / 86400.0          # Rubin timestamps are TAI; valid since 2017-01-01
ZP_NJY = 31.4                           # AB magnitude zero point for fluxes in nJy
SNR_MIN = 3.0                           # below this a measurement is given as a 3-sigma limit
SNR_PEAK = 5.0                          # the brightest nightly mean is chosen among those at least this significant
OUTLIER_SIGMA = 5.0                     # a visit this far from the median of its night and band is set aside...
OUTLIER_MIN_VISITS = 5                  # ...when that night has at least this many visits in the band...
OUTLIER_MAX_FRACTION = 0.10             # ...and no more than this fraction of them would be set aside
UNCONFIRMED_FACTOR = 5.0                # a forced measurement this many times brighter than the brightest alert of the object...
UNCONFIRMED_SNR = 20.0                  # ...and this significant, in a visit that issued no alert, is set aside as well
BAND_ORDER = "ugrizy"
MJD0 = datetime.datetime(1858, 11, 17)


def mjd_to_utc(mjd_utc, fmt="%Y-%m-%d %H:%M:%S"):
    return (MJD0 + datetime.timedelta(days=mjd_utc)).strftime(fmt)


def utc_to_mjd(s):
    t = datetime.datetime.strptime(s[:19], "%Y-%m-%d %H:%M:%S")
    return (t - MJD0).total_seconds() / 86400.0


def sexagesimal(ra_deg, dec_deg):
    """J2000 coordinates as the TNS prints them (RA to 0.001 s, Dec to 0.01 arcsec)."""
    ra_ms = int(round(ra_deg / 15.0 * 3600.0 * 1000.0)) % (24 * 3600 * 1000)
    h, rem = divmod(ra_ms, 3600 * 1000)
    m, ms = divmod(rem, 60 * 1000)
    ra = f"{h:02d}:{m:02d}:{ms / 1000.0:06.3f}"
    sign = "-" if dec_deg < 0 else "+"
    dec_cs = int(round(abs(dec_deg) * 3600.0 * 100.0))
    d, rem = divmod(dec_cs, 3600 * 100)
    mi, cs = divmod(rem, 60 * 100)
    return ra, f"{sign}{d:02d}:{mi:02d}:{cs / 100.0:05.2f}"


def galactic(ra_deg, dec_deg):
    """Galactic longitude and latitude (degrees) from J2000 equatorial coordinates."""
    a, d = math.radians(ra_deg), math.radians(dec_deg)
    x, y, z = math.cos(d) * math.cos(a), math.cos(d) * math.sin(a), math.sin(d)
    m = ((-0.0548755604162154, -0.8734370902348850, -0.4838350155487132),
         (0.4941094278755837, -0.4448296299600112, 0.7469822444972189),
         (-0.8676661490190047, -0.1980763734312015, 0.4559837761750669))
    gx, gy, gz = (r[0] * x + r[1] * y + r[2] * z for r in m)
    return math.degrees(math.atan2(gy, gx)) % 360.0, math.degrees(math.asin(max(-1.0, min(1.0, gz))))


def mag_from_flux(flux, err):
    """AB magnitude and its error, or a 3-sigma limit when the measurement is not significant."""
    if err > 0 and flux / err >= SNR_MIN:
        return ZP_NJY - 2.5 * math.log10(flux), 2.5 / math.log(10) * err / flux, None
    return None, None, (ZP_NJY - 2.5 * math.log10(3.0 * err) if err > 0 else None)


def load_photometry(path):
    """Per-visit photometry by diaObjectId: the alert measurement when there is one, else the forced one."""
    by_obj = {}
    for r in csv.DictReader(open(path, encoding="utf-8")):
        key = (r["visit"], r["band"])
        d = by_obj.setdefault(r["oid"], {})
        if key in d and (d[key]["kind"] == "detection" or r["kind"] != "detection"):
            continue
        d[key] = r
    out = {}
    for oid, d in by_obj.items():
        rows = []
        for (visit, band), r in d.items():
            flux, err, mjd_tai = float(r["psf_flux_njy"]), float(r["psf_flux_err_njy"]), float(r["mjd_tai"])
            mag, mag_err, lim = mag_from_flux(flux, err)
            rows.append({"visit": visit, "band": band, "mjd_tai": mjd_tai, "mjd_utc": mjd_tai - TAI_MINUS_UTC,
                         "utc": mjd_to_utc(mjd_tai - TAI_MINUS_UTC), "flux_njy": flux, "flux_err_njy": err,
                         "snr": flux / err if err > 0 else 0.0, "mag_ab": mag, "mag_err": mag_err, "limit_3sigma_mag": lim,
                         "kind": "alert" if r["kind"] == "detection" else "forced", "outlier": False,
                         "reliability": float(r["reliability"]) if r.get("reliability") not in ("", None, "nan") else None})
        rows.sort(key=lambda x: (x["mjd_tai"], BAND_ORDER.index(x["band"])))
        out[oid] = rows
    return out


def flag_outliers(g):
    """Mark the visits of one night and band that disagree with all the others (a cosmic ray, a passing asteroid, a bad subtraction).

    A visit is an outlier when its flux lies more than OUTLIER_SIGMA from the median of the group, in units of its own error
    or of the robust scatter of the group (1.4826 x the median absolute deviation), whichever is larger. Nothing is marked in
    a group of fewer than OUTLIER_MIN_VISITS visits, nor when more than OUTLIER_MAX_FRACTION of the visits would be marked:
    many discrepant visits mean a variable source or a poor night, not a few bad measurements.
    """
    if len(g) < OUTLIER_MIN_VISITS:
        return
    med = statistics.median(x["flux_njy"] for x in g)
    scatter = 1.4826 * statistics.median(abs(x["flux_njy"] - med) for x in g)
    far = [x for x in g if abs(x["flux_njy"] - med) > OUTLIER_SIGMA * max(x["flux_err_njy"], scatter)]
    if far and len(far) <= OUTLIER_MAX_FRACTION * len(g):
        for x in far:
            x["outlier"] = True


def flag_unconfirmed(rows):
    """Mark the forced measurements of one object that cannot be real: far brighter than any of its alerts, yet without an alert.

    A source UNCONFIRMED_FACTOR times brighter than the brightest alert of the object, measured at more than UNCONFIRMED_SNR sigma,
    would have triggered an alert in that visit. When it did not, the value comes from a defect at that position in one exposure
    (a satellite trail, a ghost, light from a bright star), not from the transient.
    """
    alerts = [x["flux_njy"] for x in rows if x["kind"] == "alert"]
    if not alerts:
        return
    top = max(alerts)
    for x in rows:
        if x["kind"] == "forced" and x["flux_njy"] > UNCONFIRMED_FACTOR * top and x["flux_njy"] > UNCONFIRMED_SNR * x["flux_err_njy"]:
            x["outlier"] = True


def nightly(rows):
    """Inverse-variance weighted mean flux per night and band (statistical errors only), outliers left out."""
    flag_unconfirmed(rows)
    groups = {}
    for r in rows:
        night = int(round(r["mjd_tai"] - 0.2))        # Rubin nights in Chile fall around MJD + 0.0 to 0.4
        groups.setdefault((night, r["band"]), []).append(r)
    out = []
    for (night, band), everything in groups.items():
        flag_outliers([x for x in everything if not x["outlier"]])
        g = [x for x in everything if not x["outlier"]]
        if not g:
            continue                              # every visit of that night and band was set aside: no nightly point
        w = [1.0 / (x["flux_err_njy"] ** 2) for x in g]
        sw = sum(w)
        flux = sum(wi * x["flux_njy"] for wi, x in zip(w, g)) / sw
        err = math.sqrt(1.0 / sw)
        mjd = sum(wi * x["mjd_utc"] for wi, x in zip(w, g)) / sw
        mag, mag_err, lim = mag_from_flux(flux, err)
        out.append({"night": mjd_to_utc(night, "%Y-%m-%d"), "band": band, "mjd_utc": mjd, "utc": mjd_to_utc(mjd),
                    "n_visits": len(g), "n_alerts": sum(1 for x in g if x["kind"] == "alert"), "n_rejected": len(everything) - len(g),
                    "flux_njy": flux, "flux_err_njy": err, "snr": flux / err, "mag_ab": mag, "mag_err": mag_err, "limit_3sigma_mag": lim})
    out.sort(key=lambda x: (x["mjd_utc"], BAND_ORDER.index(x["band"])))
    return out


def fmt(x, nd):
    return "" if x is None else f"{x:.{nd}f}"


def main():
    reports = list(csv.DictReader(open(os.path.join(SRC, "reports.csv"), encoding="utf-8")))
    status = json.load(open(os.path.join(SRC, "tns_status.json"), encoding="utf-8"))
    notes = json.load(open(os.path.join(SRC, "notes.json"), encoding="utf-8"))
    lc_files = sorted(glob.glob(os.path.join(SRC, "alerce_lightcurves_*.csv")))
    if not lc_files:
        sys.exit("no light-curve file in tools/sources/")
    lc_date = os.path.basename(lc_files[-1]).split("_")[-1].split(".")[0]
    lc_as_of = f"{lc_date[:4]}-{lc_date[4:6]}-{lc_date[6:8]}"
    phot = load_photometry(lc_files[-1])
    as_of = {}                                # objects refreshed on their own after the complete download
    for f in sorted(glob.glob(os.path.join(SRC, "alerce_update_*.csv"))):
        d = os.path.basename(f).split("_")[-1].split(".")[0]
        if d > lc_date:
            newer = load_photometry(f)
            phot.update(newer)
            as_of.update({oid: f"{d[:4]}-{d[4:6]}-{d[6:8]}" for oid in newer})

    objects, all_visits, all_nightly = [], [], []
    for rep in reports:
        name = rep["tns_name"]
        form = json.load(open(os.path.join(SRC, "forms", name + ".json"), encoding="utf-8"))
        f, sel = form["fields"], form["selects"]
        st = dict(status["default"])
        st.update(status["batches"].get(rep["report_batch"], {}))
        st.update(status["objects"].get(name, {}))
        note = notes[name]
        ra, dec = float(f["ra[value]"]), float(f["decl[value]"])
        ra_s, dec_s = sexagesimal(ra, dec)
        gl, gb = galactic(ra, dec)
        rows = phot.get(rep["dia_object_id"], [])
        nights = nightly(rows)
        alerts = [r for r in rows if r["kind"] == "alert"]
        det_nights = [n for n in nights if n["mag_ab"] is not None]
        peak = min([n for n in det_nights if n["snr"] >= SNR_PEAK] or det_nights, key=lambda n: n["mag_ab"]) if det_nights else None
        host = note.get("host") or {}
        at_type = sel["at_type"]
        confirmed = st["prefix"] == "SN" or bool(st.get("type"))
        kind = note["kind"]
        if confirmed and "candidate" in kind.lower():
            kind = st.get("type") or kind              # classified since the note was written: the official type wins
        o = {
            "imtc_id": rep["imtc_id"], "tns_name": name, "tns_prefix": st["prefix"], "designation": f"{st['prefix']} {name}",
            "status": "confirmed" if confirmed else "candidate",
            "classification": st.get("type", ""), "redshift": st.get("redshift", ""), "redshift_type": st.get("redshift_type", ""),
            "kind": kind, "possibly_nuclear": at_type.startswith("NUC"), "featured": bool(note.get("featured")),
            "ra_deg": ra, "dec_deg": dec, "ra_hms": ra_s, "dec_dms": dec_s, "gal_l_deg": round(gl, 4), "gal_b_deg": round(gb, 4),
            "field": rep["field"],
            "discovery_utc": f["discovery_datetime"], "discovery_mjd": round(utc_to_mjd(f["discovery_datetime"]), 5),
            "discovery_mag": float(f["photometry[photometry_group][0][flux]"]),
            "discovery_mag_err": float(f["photometry[photometry_group][0][flux_error]"]),
            "discovery_filter": sel["photometry[photometry_group][0][filter_value]"],
            "instrument": sel["photometry[photometry_group][0][instrument_value]"],
            "at_type": at_type, "reporter": f["reporter"], "data_source": sel["data_source_groupid"],
            "tns_report_id": rep["tns_report_id"], "tns_received_utc": rep["tns_received_utc"],
            "discovery_bibcode": st.get("discovery_bibcode", ""),
            "internal_name": f["internal_name"], "dia_object_id": rep["dia_object_id"], "other_names": st.get("other_names", []),
            "tns_url": f"https://www.wis-tns.org/object/{name}", "certificate_url": f"https://www.wis-tns.org/object/{name}/discovery-cert",
            "status_checked_utc": st.get("checked_utc", ""), "status_source": st.get("source", ""),
            "classification_credit": st.get("classification"), "later_reports": st.get("later_reports", []),
            "summary": note["summary"], "hypothesis": note.get("hypothesis", ""),
            "host": {"name": host.get("name", ""), "sep_arcsec": host.get("sep_arcsec"), "z": host.get("z"), "z_decimals": host.get("z_decimals"), "z_err": host.get("z_err"),
                     "z_type": host.get("z_type", ""), "z_source": host.get("z_source", ""), "note": host.get("note", "")},
            "remarks": f["remarks"], "non_detection_remarks": f["non_detection[archival_remarks]"],
            "n_alerts": len(alerts), "n_visits": len(rows), "n_nights": len({n["night"] for n in nights if n["n_alerts"] > 0}),
            "bands": "".join(b for b in BAND_ORDER if any(r["band"] == b for r in rows)),
            "first_alert_utc": alerts[0]["utc"] if alerts else "", "last_alert_utc": alerts[-1]["utc"] if alerts else "",
            "peak_mag": round(peak["mag_ab"], 2) if peak else None, "peak_band": peak["band"] if peak else "", "peak_utc": peak["utc"] if peak else "",
            "last_mag": round(det_nights[-1]["mag_ab"], 2) if det_nights else None, "last_band": det_nights[-1]["band"] if det_nights else "",
            "last_utc": det_nights[-1]["utc"] if det_nights else "",
            "photometry_file": f"data/photometry/{name}.csv", "lightcurve_as_of": as_of.get(rep["dia_object_id"], lc_as_of),
        }
        objects.append(o)
        for r in rows:
            all_visits.append((name, rep["dia_object_id"], r))
        for n in nights:
            all_nightly.append((name, n))

    os.makedirs(os.path.join(DATA, "photometry"), exist_ok=True)
    vis_cols = ["tns_name", "dia_object_id", "visit", "band", "mjd_tai", "utc", "flux_njy", "flux_err_njy", "snr", "mag_ab", "mag_err",
                "limit_3sigma_mag", "kind", "reliability", "outlier"]

    def vis_row(name, oid, r):
        return [name, oid, r["visit"], r["band"], f"{r['mjd_tai']:.7f}", r["utc"], f"{r['flux_njy']:.2f}", f"{r['flux_err_njy']:.2f}", f"{r['snr']:.1f}",
                fmt(r["mag_ab"], 3), fmt(r["mag_err"], 3), fmt(r["limit_3sigma_mag"], 2), r["kind"], fmt(r["reliability"], 3), "1" if r["outlier"] else ""]

    with open(os.path.join(DATA, "imtc_photometry.csv"), "w", newline="", encoding="utf-8") as g:
        w = csv.writer(g); w.writerow(vis_cols)
        for name, oid, r in all_visits:
            w.writerow(vis_row(name, oid, r))
    for o in objects:
        with open(os.path.join(DATA, "photometry", o["tns_name"] + ".csv"), "w", newline="", encoding="utf-8") as g:
            w = csv.writer(g); w.writerow(vis_cols)
            for name, oid, r in all_visits:
                if name == o["tns_name"]:
                    w.writerow(vis_row(name, oid, r))
    with open(os.path.join(DATA, "imtc_photometry_nightly.csv"), "w", newline="", encoding="utf-8") as g:
        w = csv.writer(g)
        w.writerow(["tns_name", "night", "band", "mjd_utc", "utc", "n_visits", "n_alerts", "n_rejected", "flux_njy", "flux_err_njy", "snr", "mag_ab", "mag_err",
                    "limit_3sigma_mag"])
        for name, n in all_nightly:
            w.writerow([name, n["night"], n["band"], f"{n['mjd_utc']:.5f}", n["utc"], n["n_visits"], n["n_alerts"], n["n_rejected"], f"{n['flux_njy']:.2f}", f"{n['flux_err_njy']:.2f}",
                        f"{n['snr']:.1f}", fmt(n["mag_ab"], 3), fmt(n["mag_err"], 3), fmt(n["limit_3sigma_mag"], 2)])

    flat_cols = ["imtc_id", "designation", "tns_name", "status", "classification", "redshift", "redshift_type", "kind", "possibly_nuclear",
                 "ra_deg", "dec_deg", "ra_hms", "dec_dms", "gal_l_deg", "gal_b_deg", "field", "discovery_utc", "discovery_mjd", "discovery_mag",
                 "discovery_mag_err", "discovery_filter", "instrument", "at_type", "reporter", "data_source", "tns_report_id", "tns_received_utc",
                 "discovery_bibcode", "internal_name", "dia_object_id", "other_names", "n_alerts", "n_visits", "n_nights", "bands", "first_alert_utc",
                 "last_alert_utc", "peak_mag", "peak_band", "peak_utc", "host_name", "host_sep_arcsec", "host_z", "host_z_err", "host_z_type",
                 "host_z_source", "hypothesis", "tns_url", "certificate_url", "status_checked_utc", "photometry_file", "lightcurve_as_of"]
    with open(os.path.join(DATA, "imtc_catalog.csv"), "w", newline="", encoding="utf-8") as g:
        w = csv.writer(g); w.writerow(flat_cols)
        for o in objects:
            row = dict(o)
            row.update({"other_names": "; ".join(o["other_names"]), "host_name": o["host"]["name"], "host_sep_arcsec": o["host"]["sep_arcsec"],
                        "host_z": o["host"]["z"], "host_z_err": o["host"]["z_err"], "host_z_type": o["host"]["z_type"], "host_z_source": o["host"]["z_source"],
                        "possibly_nuclear": "yes" if o["possibly_nuclear"] else "no"})
            w.writerow(["" if row[c] is None else row[c] for c in flat_cols])
    release = json.load(open(os.path.join(SRC, "release.json"), encoding="utf-8"))
    meta = {"name": "Idov Mamane Transient Catalog (IMTC)", "title": release["title"], "version": release["version"], "release_date": release["date"],
            "generated_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M"),
            "lightcurve_as_of": lc_as_of, "n_objects": len(objects), "license": "CC BY 4.0 (catalogue compilation and notes); see data/README.md for source data credits"}
    json.dump({"meta": meta, "objects": objects}, open(os.path.join(DATA, "imtc_catalog.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"{len(objects)} objects | {len(all_visits)} visits | {len(all_nightly)} nightly points | light curves as of {lc_as_of}")
    for o in objects:
        print(f"{o['imtc_id']} {o['designation']:13s} {o['status']:9s} {o['field']:11s} {o['ra_hms']} {o['dec_dms']} l={o['gal_l_deg']:.1f} b={o['gal_b_deg']:.1f} disc {o['discovery_utc']} "
              f"{o['discovery_mag']:.2f}±{o['discovery_mag_err']:.2f} {o['discovery_filter']:7s} {o['at_type'][:3]} | alerts {o['n_alerts']:3d} nights {o['n_nights']:2d} {o['bands']:5s} peak {o['peak_mag']} {o['peak_band']} {o['peak_utc'][:10]}")


if __name__ == "__main__":
    main()
