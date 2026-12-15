#!/usr/bin/env python3
"""Add an object to the catalogue sources once its report has been accepted by the Transient Name Server.

    python3 tools/add_object.py --name 2026abcd --dia-object-id 171300000000000000 --field ELAIS-S1 \\
            --report-id 337100 --received "2026-12-16 02:10:11" --form report.json \\
            --kind "Supernova candidate" --summary "One or two sentences on what the light curve shows."

--form is the report as submitted: a JSON file {"fields": {...}, "selects": {...}} holding the values of the
TNS "AT report" form under the names of its fields, as in the files of tools/sources/forms/.

Writes  tools/sources/reports.csv              one more row, with the next IMTC identifier
        tools/sources/forms/<name>.json        the report as submitted
        tools/sources/notes.json               a new entry: kind, summary, optional hypothesis; the host is left empty
        tools/sources/tns_status.json          the status at reception (AT, unclassified) and its date

Nothing is downloaded and nothing is sent. Then run tools/update.py to fetch the light curve and rebuild,
and complete the note (host, hypothesis) in tools/sources/notes.json.
Standard library only.
"""
import argparse, csv, json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "tools", "sources")
NEEDED_FIELDS = ["ra[value]", "decl[value]", "reporter", "discovery_datetime", "internal_name", "remarks", "non_detection[archival_remarks]",
                 "photometry[photometry_group][0][flux]", "photometry[photometry_group][0][flux_error]"]
NEEDED_SELECTS = ["data_source_groupid", "at_type", "photometry[photometry_group][0][filter_value]", "photometry[photometry_group][0][instrument_value]"]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--name", required=True, help="TNS name without prefix, e.g. 2026abcd")
    ap.add_argument("--dia-object-id", required=True, help="Rubin diaObjectId")
    ap.add_argument("--field", required=True, help="COSMOS, ECDFS, EDFS, ELAIS-S1, XMM-LSS or 'Wide survey'")
    ap.add_argument("--report-id", required=True, help="number of the TNS discovery report")
    ap.add_argument("--received", required=True, help="time of reception by the TNS, 'YYYY-MM-DD HH:MM:SS' (UT)")
    ap.add_argument("--form", required=True, help="JSON file of the report as submitted")
    ap.add_argument("--kind", required=True, help="short description, e.g. 'Supernova candidate'")
    ap.add_argument("--summary", required=True, help="one or two sentences for the object page")
    ap.add_argument("--hypothesis", default="", help="optional research hypothesis (an unverified interpretation)")
    a = ap.parse_args()

    name = a.name.strip().replace("AT", "").replace("SN", "").strip()
    if not re.fullmatch(r"20\d\d[a-z]{1,5}", name):
        sys.exit(f"unexpected TNS name: {a.name!r}")
    if not re.fullmatch(r"\d{4}-\d\d-\d\d \d\d:\d\d:\d\d", a.received):
        sys.exit("--received must look like 2026-12-16 02:10:11")
    if not a.dia_object_id.isdigit() or not a.report_id.isdigit():
        sys.exit("--dia-object-id and --report-id are numbers")

    form = json.load(open(a.form, encoding="utf-8"))
    fields = form.get("fields") or form.get("champs") or {}
    selects = form.get("selects") or form.get("listes") or {}
    selects = {k: (v.get("t", "") if isinstance(v, dict) else v) for k, v in selects.items()}      # keep the displayed text of each list
    missing = [k for k in NEEDED_FIELDS if not str(fields.get(k, "")).strip()] + [k for k in NEEDED_SELECTS if not str(selects.get(k, "")).strip()]
    if missing:
        sys.exit("the report file lacks: " + ", ".join(missing))
    if fields["internal_name"] != "LSST-AP-DO-" + a.dia_object_id:
        sys.exit(f"the internal name of the report ({fields['internal_name']}) does not match --dia-object-id")

    reports_path = os.path.join(SRC, "reports.csv")
    with open(reports_path, encoding="utf-8", newline="") as fh:
        rd = csv.DictReader(fh)
        cols, reports = rd.fieldnames, list(rd)
    if any(r["tns_name"] == name for r in reports):
        sys.exit(f"{name} is already in reports.csv")
    if any(r["dia_object_id"] == a.dia_object_id for r in reports):
        sys.exit(f"diaObjectId {a.dia_object_id} is already in reports.csv")
    notes_path = os.path.join(SRC, "notes.json")
    notes = json.load(open(notes_path, encoding="utf-8"))
    form_path = os.path.join(SRC, "forms", name + ".json")
    if name in notes or os.path.exists(form_path):
        sys.exit(f"{name} already has a note or a report file")

    imtc_id = "IMTC-%03d" % (max(int(r["imtc_id"].split("-")[1]) for r in reports) + 1)
    row = {"imtc_id": imtc_id, "tns_name": name, "dia_object_id": a.dia_object_id, "field": a.field, "tns_report_id": a.report_id,
           "tns_received_utc": a.received, "report_batch": a.received[:10]}
    with open(form_path, "w", encoding="utf-8") as g:
        json.dump({"tns_name": name, "dia_object_id": a.dia_object_id, "fields": fields, "selects": selects}, g, indent=1, ensure_ascii=False)
        g.write("\n")
    notes[name] = {"kind": a.kind, "summary": a.summary, "host": {}, "hypothesis": a.hypothesis}
    with open(notes_path, "w", encoding="utf-8") as g:
        json.dump(notes, g, indent=1, ensure_ascii=False)
        g.write("\n")
    status_path = os.path.join(SRC, "tns_status.json")
    status = json.load(open(status_path, encoding="utf-8"))
    status["objects"][name] = {"checked_utc": a.received[:16], "source": "TNS reply to the discovery report"}
    with open(status_path, "w", encoding="utf-8") as g:
        json.dump(status, g, indent=1, ensure_ascii=False)
        g.write("\n")
    with open(reports_path, "w", encoding="utf-8", newline="") as g:
        w = csv.DictWriter(g, fieldnames=cols)
        w.writeheader()
        w.writerows(reports + [row])
    print(f"{imtc_id} = AT {name} added ({a.field}, report {a.report_id}).")
    print("Next: python3 tools/update.py   then complete its entry in tools/sources/notes.json (host, hypothesis) and read its page.")


if __name__ == "__main__":
    main()
