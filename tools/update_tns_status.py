#!/usr/bin/env python3
"""Refresh the official status of the catalogue objects from the public catalogue of the Transient Name Server.

    python3 tools/update_tns_status.py --file tns_public_objects.csv.zip     a catalogue file downloaded beforehand
    python3 tools/update_tns_status.py --name "Your Name"                    download today's file (about 15 MB)
    options: --dry-run (print the changes, write nothing), --save FILE (keep the downloaded file),
             --label TEXT (source written with the check, for a file that is not the daily one)

Reads   tools/sources/reports.csv, tools/sources/tns_status.json
Writes  tools/sources/tns_status.json

What is refreshed for each object: name prefix (AT, SN ...), type, redshift, names given by other groups and
bibliographic codes. What is left to a person: the credits of a classification (group, classifiers, spectrum,
report number and date), which are on the TNS object page, and the notes in tools/sources/notes.json. The
script lists what needs such a check.

The TNS asks every program to identify itself in its User-Agent (a "tns_marker" with a name). The name comes
from --name or from the TNS_MARKER_NAME environment variable; the script never invents one and downloads
nothing without it. The daily file is rebuilt at 00:00 UTC, so one download a day is enough.

Standard library only.
"""
import argparse, csv, io, json, os, sys, urllib.request, zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "tools", "sources")
STATUS = os.path.join(SRC, "tns_status.json")
URL = "https://www.wis-tns.org/sites/default/files/tns_public_objects/tns_public_objects.csv.zip"
SOURCE_LABEL = "TNS public catalogue (daily CSV)"


def download(name, save=None):
    marker = 'tns_marker{"tns_id":0,"type": "guest", "name":"%s"}' % name.replace('"', "")
    req = urllib.request.Request(URL, headers={"user-agent": marker})
    with urllib.request.urlopen(req, timeout=300) as r:
        data = r.read()
    if save:
        with open(save, "wb") as g:
            g.write(data)
    return data


def read_catalogue(data):
    """(snapshot date, rows by name) from the zipped CSV: a date line, a header line, one line per object."""
    z = zipfile.ZipFile(io.BytesIO(data))
    text = z.read(z.namelist()[0]).decode("utf-8", "replace")
    first, _, rest = text.partition("\n")
    snapshot = first.strip().strip('"')
    if len(snapshot) < 16 or snapshot[4] != "-":
        sys.exit(f"unexpected first line in the catalogue file: {snapshot[:60]!r}")
    rows = {r["name"]: r for r in csv.DictReader(io.StringIO(rest))}
    return snapshot[:16], rows


def effective(status, name, batch):
    st = dict(status["default"])
    st.update(status["batches"].get(batch, {}))
    st.update(status["objects"].get(name, {}))
    return st


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--file", help="a tns_public_objects.csv.zip downloaded beforehand")
    ap.add_argument("--name", default=os.environ.get("TNS_MARKER_NAME", ""), help="name sent to the TNS in the User-Agent when downloading")
    ap.add_argument("--save", help="keep the downloaded file under this path")
    ap.add_argument("--label", default=SOURCE_LABEL, help="source written with the check (default: %(default)s)")
    ap.add_argument("--dry-run", action="store_true", help="print the changes without writing them")
    a = ap.parse_args()

    if a.file:
        data = open(a.file, "rb").read()
    elif a.name.strip():
        data = download(a.name.strip(), a.save)
    else:
        sys.exit("give --file <tns_public_objects.csv.zip>, or a name with --name or TNS_MARKER_NAME to download the file")
    snapshot, rows = read_catalogue(data)
    print(f"TNS public catalogue of {snapshot} UT, {len(rows)} objects")

    reports = list(csv.DictReader(open(os.path.join(SRC, "reports.csv"), encoding="utf-8")))
    status = json.load(open(STATUS, encoding="utf-8"))
    changes, todo, absent, older = [], [], [], []
    for rep in reports:
        name = rep["tns_name"]
        row = rows.get(name)
        if row is None:
            absent.append(name)
            continue
        old = effective(status, name, rep["report_batch"])
        if (old.get("checked_utc") or "") > snapshot:
            older.append(name)               # the status on record was checked after this file was made
            continue
        own = "LSST-AP-DO-" + rep["dia_object_id"]
        others = [n.strip() for n in (row.get("internal_names") or "").split(",") if n.strip() and n.strip() != own]
        new = {"prefix": row["name_prefix"], "type": row.get("type", ""), "redshift": row.get("redshift", ""), "other_names": others,
               "discovery_bibcode": row.get("Discovery_ADS_bibcode", ""), "checked_utc": snapshot, "source": a.label}
        entry = dict(status["objects"].get(name, {}))
        what = []
        if new["prefix"] != old.get("prefix"):
            what.append(f"prefix {old.get('prefix')} -> {new['prefix']}")
        if new["type"] != (old.get("type") or ""):
            what.append(f"type {old.get('type') or 'none'} -> {new['type'] or 'none'}")
        if new["redshift"] != (old.get("redshift") or ""):
            what.append(f"redshift {old.get('redshift') or 'none'} -> {new['redshift'] or 'none'}")
        added = [n for n in others if n not in (old.get("other_names") or [])]
        if added:
            what.append("also reported as " + ", ".join(added))
            todo.append(f"{name}: new name(s) {', '.join(added)}; add an entry to later_reports in tns_status.json if the report is worth describing")
        if new["discovery_bibcode"] and new["discovery_bibcode"] != (old.get("discovery_bibcode") or ""):
            what.append(f"discovery report {new['discovery_bibcode']}")
        entry.update(new)
        class_codes = [c.strip() for c in (row.get("Class_ADS_bibcodes") or "").split(",") if c.strip()]
        if new["type"]:
            cc = dict(entry.get("classification") or {})
            if cc.get("type") != new["type"] or (new["redshift"] and cc.get("redshift") != new["redshift"]):
                cc.update({"type": new["type"], "redshift": new["redshift"]})
                todo.append(f"{name}: classified {new['type']}; copy the credits (group, classifiers, spectrum, report number and date) from "
                            f"https://www.wis-tns.org/object/{name} into tns_status.json, and review its entry in notes.json")
            if class_codes and not cc.get("bibcode"):
                cc["bibcode"] = class_codes[0]
            entry["classification"] = cc
        elif entry.get("classification"):
            what.append("the classification on record is no longer in the TNS catalogue")
            todo.append(f"{name}: the TNS no longer lists a type; check the object page before changing anything by hand")
        if what:
            changes.append(f"{row['name_prefix']} {name}: " + "; ".join(what))
        status["objects"][name] = entry

    for line in changes:
        print("CHANGE ", line)
    for line in todo:
        print("TO DO  ", line)
    if absent:
        print(f"not in this file yet ({len(absent)}): {', '.join(absent)}")
    if older:
        print(f"already checked after {snapshot} ({len(older)}): {', '.join(older)}")
    print(f"{len(changes)} change(s)" + (" (dry run: nothing written)" if a.dry_run else ""))
    if not a.dry_run:
        text = json.dumps(status, indent=1, ensure_ascii=False) + "\n"
        tmp = STATUS + ".part"
        with open(tmp, "w", encoding="utf-8") as g:
            g.write(text)
        os.replace(tmp, STATUS)


if __name__ == "__main__":
    main()
