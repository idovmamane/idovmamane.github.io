#!/usr/bin/env python3
"""Update the catalogue in one command: new photometry, official status, data files, images, site.

    python3 tools/update.py                      photometry + rebuild (the TNS step runs only if a name or a file is given)
    python3 tools/update.py --tns-file FILE      use a TNS catalogue file downloaded beforehand
    python3 tools/update.py --tns-name "Name"    download the TNS catalogue under that name (or set TNS_MARKER_NAME)
    python3 tools/update.py --offline            rebuild from tools/sources/ without downloading anything

Steps, in order; the run stops at the first failure and what was already on disk stays valid:
    1. fetch_photometry.py     Rubin light curves from ALeRCE           -> tools/sources/alerce_lightcurves_<date>.csv
    2. update_tns_status.py    prefix, type, redshift, other names      -> tools/sources/tns_status.json
    3. build_catalog.py        data files                               -> data/
    4. fetch_finders.py        archival images of objects without one   -> assets/img/finders/
    5. build_site.py           the pages                                -> *.html

Nothing is published by this script. Read the list of changes it prints, look at the pages, then commit.
Adding a new object is a manual step, described in the README.
"""
import argparse, os, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, "tools")


def run(title, script, *args):
    print(f"\n== {title}", flush=True)
    r = subprocess.run([sys.executable, os.path.join(TOOLS, script), *args], cwd=ROOT)
    if r.returncode:
        sys.exit(f"stopped: {script} failed (exit code {r.returncode})")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--offline", action="store_true", help="download nothing")
    ap.add_argument("--tns-file", help="a tns_public_objects.csv.zip downloaded beforehand")
    ap.add_argument("--tns-name", default=os.environ.get("TNS_MARKER_NAME", ""), help="name sent to the TNS when downloading its catalogue")
    a = ap.parse_args()
    if sys.version_info < (3, 12):
        sys.exit("Python 3.12 or later is needed (build_site.py relies on its f-string syntax); this is Python %d.%d" % sys.version_info[:2])

    if not a.offline:
        run("Rubin photometry (ALeRCE)", "fetch_photometry.py", "--replace")
    if a.tns_file:
        run("Official status (TNS catalogue file)", "update_tns_status.py", "--file", a.tns_file)
    elif a.tns_name.strip() and not a.offline:
        run("Official status (TNS catalogue download)", "update_tns_status.py", "--name", a.tns_name.strip())
    else:
        print("\n== Official status: skipped (no --tns-file, and no name to download the TNS catalogue)")
    run("Data files", "build_catalog.py")
    if not a.offline:
        run("Archival images of new objects", "fetch_finders.py", os.path.join(ROOT, "assets", "img", "finders"))
    run("Pages", "build_site.py")
    print("\nDone. Nothing was published: review the changes (git status, git diff --stat), open the pages, then commit.")


if __name__ == "__main__":
    main()
